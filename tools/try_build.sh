#!/bin/bash
# Starts the file that tools/build_safe.py made and takes pictures of it. Used by .github/workflows/linux-mac-test.yml: try_build.sh FOLDER
OUT="$(cd "$1" && pwd)"; cd "$(dirname "$0")/.." || exit 1
if [ "$(uname)" = Darwin ]; then
  python tools/mac_probe.py
  ditto -x -k dist/RollsOfExile-Safe-Mac.zip /tmp/try && codesign -dv "/tmp/try/Rolls of Exile Safe.app" 2>&1 | grep -i "sign\|format"
  "/tmp/try/Rolls of Exile Safe.app/Contents/MacOS/Rolls of Exile Safe" > "$OUT/app.txt" 2>&1 & P=$!
  sleep 20; screencapture -x "$OUT/mac.png"
  D="$HOME/Library/Application Support/PoE2Roller"
else
  [ -z "$DISPLAY" ] && exec dbus-run-session -- xvfb-run -a -s "-screen 0 1400x1000x24" bash "$0" "$OUT"
  openbox & sleep 1
  dist/RollsOfExile-Safe-Linux > "$OUT/app.txt" 2>&1 & P=$!
  sleep 8; import -window root "$OUT/linux.png"
  D="$HOME/.local/share/PoE2Roller"
fi
kill -0 $P && echo "It runs." || echo "It ISN'T running."
ls -la "$D"; cat "$D/errors.log" 2>/dev/null; echo "What it printed:"; cat "$OUT/app.txt"
kill $P; exit 0
