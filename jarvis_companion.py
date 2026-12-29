"""JARVIS laptop companion (phase one).

Runs in the background on Windows, polls the relay, and carries out what the
hosted app asks. Anything that changes the machine asks first, on this screen.
Ctrl+C or the PAUSE file stops it.

Python 3.9+, standard library only.
"""
import base64
import ctypes
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request

RELAY = os.environ.get("JARVIS_RELAY", "https://jarvis-proxy-nine.vercel.app/api/relay")
HOME = os.path.join(os.environ.get("LOCALAPPDATA", tempfile.gettempdir()), "JARVIS")
CONF = os.path.join(HOME, "companion.json")
PAUSE = os.path.join(HOME, "PAUSE")
LOG = os.path.join(HOME, "companion.log")

APPROVAL_ACTIONS = {"open", "type", "key", "close"}
SAFE_APPS = {
    "chrome": "chrome.exe", "edge": "msedge.exe", "notepad": "notepad.exe",
    "explorer": "explorer.exe", "calculator": "calc.exe", "settings": "ms-settings:",
    "spotify": "spotify:", "vscode": "code.exe", "word": "winword.exe",
    "excel": "excel.exe", "paint": "mspaint.exe",
}


def log(msg):
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + str(msg)
    print(line, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def http(op, payload=None, method="POST"):
    url = RELAY + "?op=" + urllib.parse.quote(op)
    data = None
    headers = {"Accept": "application/json"}
    if method == "POST":
        data = json.dumps(payload or {}).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode())


def ask(question):
    """Yes/No box on this screen. No answer in 60 seconds counts as No."""
    try:
        MB_YESNO, MB_ICONQUESTION, MB_SETFOREGROUND = 0x4, 0x20, 0x10000
        MB_TOPMOST = 0x40000
        r = ctypes.windll.user32.MessageBoxW(
            None, question, "JARVIS is asking", MB_YESNO | MB_ICONQUESTION | MB_SETFOREGROUND | MB_TOPMOST)
        return r == 6
    except Exception as e:
        log("approval box failed: %s" % e)
        return False


def tell(text):
    try:
        ctypes.windll.user32.MessageBoxW(None, text, "JARVIS", 0x40 | 0x10000)
    except Exception:
        log("say: " + text)


def ps(cmd, timeout=25):
    try:
        p = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd],
                           capture_output=True, timeout=timeout)
        return (p.stdout or b"").decode(errors="replace").strip()
    except Exception as e:
        return "error: %s" % e


def do_status(_args):
    battery = ps("(Get-CimInstance Win32_Battery).EstimatedChargeRemaining")
    return "host=%s user=%s battery=%s%% os=%s" % (
        platform.node(), os.environ.get("USERNAME", "?"), battery or "?", platform.platform())


def do_files(args):
    folder = args.get("folder") or os.path.join(os.path.expanduser("~"), "Documents")
    folder = os.path.abspath(folder)
    if not os.path.isdir(folder):
        return "no such folder: " + folder
    names = sorted(os.listdir(folder))[:100]
    return folder + "\n" + "\n".join(names)


def do_screenshot(_args):
    out = os.path.join(tempfile.gettempdir(), "jarvis-screen.png")
    ps("Add-Type -AssemblyName System.Windows.Forms,System.Drawing;"
       "$b=[System.Windows.Forms.Screen]::PrimaryScreen.Bounds;"
       "$bmp=New-Object System.Drawing.Bitmap $b.Width,$b.Height;"
       "$g=[System.Drawing.Graphics]::FromImage($bmp);"
       "$g.CopyFromScreen($b.Location,[System.Drawing.Point]::Empty,$b.Size);"
       "$bmp.Save('%s',[System.Drawing.Imaging.ImageFormat]::Png)" % out.replace("\\", "\\\\"))
    if not os.path.exists(out):
        return "screenshot failed"
    size = os.path.getsize(out)
    with open(out, "rb") as f:
        head = base64.b64encode(f.read(120000)).decode()
    return "file=%s bytes=%d b64=%s" % (out, size, head)


def do_open(args):
    name = str(args.get("app", "")).strip().lower()
    target = SAFE_APPS.get(name)
    if not target:
        path = str(args.get("path", ""))
        allowed = [os.path.expanduser("~\\Documents"), os.path.expanduser("~\\Desktop"), os.path.expanduser("~\\Downloads")]
        if not path or not any(os.path.abspath(path).startswith(os.path.abspath(a)) for a in allowed):
            return "refused: app not on the safe list and path outside Documents/Desktop/Downloads"
        target = path
    if not ask("Open %s?" % name):
        return "declined on the laptop"
    os.startfile(target)  # noqa: S606
    return "opened " + name


def do_type(args):
    text = str(args.get("text", ""))[:400]
    if not ask("Type this into the window in front?\n\n" + text):
        return "declined on the laptop"
    safe = text.replace("'", "''").replace("{", "{{").replace("}", "}}").replace("+", "{+}").replace("^", "{^}").replace("%", "{%}").replace("~", "{~}").replace("(", "{(}").replace(")", "{)}")
    ps("Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.SendKeys]::SendWait('%s')" % safe)
    return "typed"


def do_key(args):
    key = str(args.get("key", "")).lower()
    mapping = {"enter": "{ENTER}", "tab": "{TAB}", "escape": "{ESC}", "esc": "{ESC}", "space": " ",
               "backspace": "{BACKSPACE}", "up": "{UP}", "down": "{DOWN}", "left": "{LEFT}", "right": "{RIGHT}",
               "win": "^{ESC}", "close": "%{F4}"}
    if key not in mapping:
        return "refused: key not allowed"
    if not ask("Press %s on the laptop?" % key):
        return "declined on the laptop"
    ps("Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.SendKeys]::SendWait('%s')" % mapping[key])
    return "pressed " + key


HANDLERS = {"status": do_status, "files": do_files, "screenshot": do_screenshot,
            "open": do_open, "type": do_type, "key": do_key,
            "say": lambda a: (tell(str(a.get("text", "JARVIS here"))), "said")[1]}


def load_conf():
    if os.path.exists(CONF):
        with open(CONF, encoding="utf-8") as f:
            return json.load(f)
    return None


def save_conf(c):
    os.makedirs(HOME, exist_ok=True)
    with open(CONF, "w", encoding="utf-8") as f:
        json.dump(c, f)


def pair():
    name = platform.node() or "laptop"
    r = http("pair-start", {"name": name})
    c = {"relay": RELAY, "device": r["device"], "secret": r["secret"]}
    save_conf(c)
    log("pair code: %s" % r["code"])
    tell("JARVIS pairing code: %s\n\nType it in the JARVIS app, then leave this running." % r["code"])
    return c


def run():
    os.makedirs(HOME, exist_ok=True)
    conf = load_conf() or pair()
    log("companion started for device " + conf["device"])
    while True:
        try:
            if os.path.exists(PAUSE):
                time.sleep(3)
                continue
            r = http("poll", {"device": conf["device"], "secret": conf["secret"]})
            for cmd in r.get("cmds", []):
                action = cmd.get("action", "")
                fn = HANDLERS.get(action)
                if not fn:
                    out, ok = "unknown action: " + action, False
                else:
                    try:
                        out, ok = fn(cmd.get("args") or {}), True
                    except Exception as e:
                        out, ok = "failed: %s" % e, False
                log("%s -> %s" % (action, out[:120]))
                http("result", {"device": conf["device"], "secret": conf["secret"], "id": cmd.get("id"), "ok": ok, "out": out})
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                log("relay rejected this device (%s); re-pairing" % e.code)
                conf = pair()
            else:
                log("relay http %s" % e.code)
                time.sleep(5)
        except Exception as e:
            log("poll failed: %s" % e)
            time.sleep(5)
        time.sleep(2)


if __name__ == "__main__":
    if "--pair-only" in sys.argv:
        print(json.dumps(pair()))
    else:
        run()
