#!/bin/bash
# Starts Rolls of Exile on Linux, for people who want to run the code themselves (most players take the ready-made file from the releases).
# On the first launch it sets up the program's libraries in ~/.local/share/PoE2Roller; later launches just open the program.
# Needs Python 3.9+ with tkinter and venv (Ubuntu, Debian: python3-tk python3-venv; Fedora: python3-tkinter; Arch: tk).
cd "$(dirname "$(readlink -f "$0")")" || exit 1
ROOT="${XDG_DATA_HOME:-$HOME/.local/share}/PoE2Roller"
VENV="$ROOT/venv"
PACKAGES="pyautogui pyperclip pynput"

say_it() { echo "$1" >&2; command -v notify-send >/dev/null && notify-send -a "Rolls of Exile" "Rolls of Exile" "$1"; }

if ! python3 -c "import sys, tkinter, venv; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >/dev/null 2>&1; then
  say_it "Rolls of Exile needs Python 3.9 or newer with tkinter and venv. Ubuntu, Debian: sudo apt install python3-tk python3-venv. Fedora: sudo dnf install python3-tkinter. Arch: sudo pacman -S tk."
  exit 1
fi
if [ ! -x "$VENV/bin/python3" ]; then
  mkdir -p "$ROOT"
  python3 -m venv "$VENV" || { say_it "Could not set up the program's folder in $ROOT."; exit 1; }
fi
if ! "$VENV/bin/python3" -c "import pyautogui, pyperclip, pynput" >/dev/null 2>&1; then
  echo "Installing the program's libraries (first launch only)..."
  "$VENV/bin/python3" -m pip install --quiet $PACKAGES || { say_it "Could not install $PACKAGES. Check the internet connection."; exit 1; }
fi
# one more library, for the damage check on the Build page: the program runs without it, so it's tried once a week and never stops the start
if ! "$VENV/bin/python3" -c "import lupa" >/dev/null 2>&1 && [ -z "$(find "$ROOT/lupa_tried.txt" -mtime -7 2>/dev/null)" ]; then
  touch "$ROOT/lupa_tried.txt"
  "$VENV/bin/python3" -m pip install --quiet --retries 1 --timeout 15 --only-binary ":all:" lupa >/dev/null 2>&1
fi
exec "$VENV/bin/python3" poe2_roller.py
