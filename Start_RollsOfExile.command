#!/bin/bash
# Starts Rolls of Exile (formerly PoE2 Roller) on a Mac (double-click it in Finder). On the first launch it sets up the program's
# libraries in ~/Library/Application Support/PoE2Roller; later launches just open the program.
# Needs Python 3.9+ from python.org (Homebrew's Python often has no tkinter, which the window needs).
cd "$(dirname "$0")" || exit 1
ROOT="$HOME/Library/Application Support/PoE2Roller"
VENV="$ROOT/venv"
PACKAGES="pyautogui pyperclip pynput"

say_box() { osascript -e "display dialog \"$1\" with title \"Rolls of Exile\" buttons {\"OK\"} default button 1" >/dev/null 2>&1 || echo "$1"; }

usable() { "$1" -c "import sys, tkinter; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >/dev/null 2>&1; }

PY=""
for p in "$VENV/bin/python3" /Library/Frameworks/Python.framework/Versions/Current/bin/python3 \
         /usr/local/bin/python3 /opt/homebrew/bin/python3 "$(command -v python3)"; do
  if [ -n "$p" ] && [ -x "$p" ] && usable "$p"; then PY="$p"; break; fi
done
if [ -z "$PY" ]; then
  say_box "Rolls of Exile needs Python 3.9 or newer with tkinter. Install it from python.org (the macOS installer), then double-click Start_PoE2Roller.command again."
  open "https://www.python.org/downloads/macos/"
  exit 1
fi

if [ ! -x "$VENV/bin/python3" ]; then
  mkdir -p "$ROOT"
  "$PY" -m venv "$VENV" || { say_box "Could not set up the program folder in $ROOT."; exit 1; }
fi
if ! "$VENV/bin/python3" -c "import pyautogui, pyperclip, pynput" >/dev/null 2>&1; then
  echo "Installing the program's libraries (first launch only)..."
  "$VENV/bin/python3" -m pip install --quiet --upgrade pip
  "$VENV/bin/python3" -m pip install --quiet $PACKAGES || { say_box "Could not install $PACKAGES. Check the internet connection."; exit 1; }
fi
# one more library, for the damage check on the Build page: the program runs without it, so it's tried once a week and never stops the start
if ! "$VENV/bin/python3" -c "import lupa" >/dev/null 2>&1 && [ -z "$(find "$ROOT/lupa_tried.txt" -mtime -7 2>/dev/null)" ]; then
  touch "$ROOT/lupa_tried.txt"
  "$VENV/bin/python3" -m pip install --quiet --retries 1 --timeout 15 --only-binary ":all:" lupa >/dev/null 2>&1
fi
exec "$VENV/bin/python3" poe2_roller.py
