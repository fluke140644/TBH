# TBH Trainer — Build Guide

This project is built with **PyInstaller**. It produces a single-file, console-less GUI trainer.
**Python comes bundled in the folder, so you don't need to install anything.**

> Final distributable file: **`dist\TBH-Trainer.exe`**

---

## 0. Requirements

- **Windows 10/11 (64-bit)**
- Nothing else. Python (3.12) + all required libraries (`tkinter`, `frida`,
  `cryptography`, `pyinstaller`) are already bundled inside the `python\` subfolder.

> ⚠️ Do not delete/move the `python\` folder — the build uses it.

---

## 1. Build (one click)

```
build_panel.bat
```

This file:
1. Closes any running `TBH-Trainer.exe` (prevents file-lock errors)
2. Uses the bundled Python to encrypt `src/*.js` → `hooks/*.enc` (including `agent.enc`)
3. Runs PyInstaller: `panel.py` → `dist\TBH-Trainer.exe` (onefile, `--noconsole`)

`hooks/` + `data/items.json` are embedded into the exe. The first build may take a few minutes.

> If you only want to re-encrypt the hooks, run `RUN-BUILD.bat`
> (it does NOT run PyInstaller, only `build.py`).

### Common errors
| Error | Fix |
|------|------|
| `Gomulu Python bulunamadi` (bundled Python not found) | You deleted the `python\` folder — restore the folder to its original state |
| `Erisim engellendi` (access denied, exe can't be written) | Close the running `TBH-Trainer.exe` |

---

## 2. Project structure

```
panel.py               -> Main program (GUI trainer, the source being compiled)
src/*.js               -> Cheat (hook) source code
build.py               -> encrypts src/*.js -> hooks/*.enc
hooks/*.enc            -> Encrypted hooks (embedded into the exe)
data/items.json        -> Item catalog (embedded into the exe)
python\                -> Bundled Python 3.12 + libraries (DO NOT DELETE)
RUN-BUILD.bat          -> only updates hooks/*.enc
build_panel.bat        -> builds with PyInstaller -> dist\TBH-Trainer.exe
dist\TBH-Trainer.exe   -> Build output (created after building)
```

---

## 3. Distributing the output

After building, share the resulting `dist\TBH-Trainer.exe`. There is no license/UUID
system — the exe runs directly when opened, with all features enabled. The end user just
runs the exe (while the game is open).

---

## 4. Honest notes

- Frida injection may be flagged by behavior-based AV engines (Defender, DeepInstinct) —
  this is the tool's genuine behavior, so it "can't be fixed" by a build tool.
- Some engines on VirusTotal may warn; this is expected.
