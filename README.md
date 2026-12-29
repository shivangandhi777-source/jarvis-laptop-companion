# JARVIS laptop companion (phase one)

This is the small piece that runs on the Windows laptop. The hosted JARVIS app
(https://shivangandhi777-source.github.io/jarvis/) talks to it through the relay,
so you can ask the app to do something on the laptop from your phone or the iPad.

Nothing here needs a paid service. No key is stored on the laptop.

## What it can do in phase one

| What the app asks | What happens |
| --- | --- |
| status | hostname, user, battery, Windows version |
| files | lists one folder (Documents by default) |
| screenshot | saves a PNG to the temp folder and returns a preview |
| open | opens an app from a short safe list (chrome, edge, notepad, explorer, calculator, settings, spotify, vscode, word, excel, paint) or a file inside Documents, Desktop or Downloads |
| type | types text into the window in front |
| key | presses enter, tab, esc, space, backspace, arrows, win, alt+F4 |
| say | shows a message box |

`open`, `type` and `key` always ask on the laptop screen first. If nobody says
yes, nothing happens. That is the safety design, unchanged.

## First-time setup on the laptop (about five minutes, once)

1. Install Python 3 from python.org (or the Microsoft Store). During install,
   tick **Add Python to PATH**. This is the only thing that has to be installed.
2. Put this folder in `Documents\JARVIS`.
3. Double-click `start.bat`. A box appears with a six-digit code.
4. Open the pairing page and type that code: https://jarvis-proxy-nine.vercel.app/api/laptop
   (The JARVIS app gets a Laptop panel that does the same thing; the page works today.)
5. Leave it running. It sits in the background and costs nothing.

## Everyday

- It starts when you double-click `start.bat`. To have it start with Windows,
  put a shortcut to `start.bat` in `shell:startup`.
- **Stop it:** open Task Manager and end `pythonw.exe`, or create an empty file
  named `PAUSE` in `%LOCALAPPDATA%\JARVIS` to make it stop taking commands
  without closing it.
- **Unpair:** delete `%LOCALAPPDATA%\JARVIS\companion.json`. The old code stops
  working immediately.
- Log of what it did: `%LOCALAPPDATA%\JARVIS\companion.log`.

## What it deliberately cannot do

- It cannot be reached from the internet directly. It only calls out.
- It cannot run arbitrary commands or scripts, only the actions in the table.
- It cannot touch files outside Documents, Desktop and Downloads.
- It will not act while the `PAUSE` file exists.
