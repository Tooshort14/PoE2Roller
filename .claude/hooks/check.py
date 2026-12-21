"""Claude Code runs this by itself (see .claude/settings.json). It never changes the app.

After an edit:         a Python file must still parse and a JSON file must still load.
When Claude finishes:  if the app, tests or data changed since the last pass, run the quick tests. A failure goes
                       back to Claude once, so a broken app isn't handed over by accident.
Exit code 2 = show the message to Claude; 0 = fine.
"""
import ast
import glob
import hashlib
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SEEN = os.path.join(ROOT, ".claude", ".last_check")       # fingerprint of the code that last passed (not in git)


def fingerprint():
    h = hashlib.sha256()
    for pattern in ("*.py", "tests/*.py", "data/*"):
        for path in sorted(glob.glob(os.path.join(ROOT, pattern))):
            if os.path.isfile(path):
                h.update(os.path.basename(path).encode())
                with open(path, "rb") as f:
                    h.update(f.read())
    return h.hexdigest()


def remember(value):
    with open(SEEN, "w", encoding="ascii") as f:
        f.write(value)


def complain(text):
    sys.stderr.buffer.write((text + "\n").encode("utf-8"))
    sys.exit(2)


def after_edit(path):
    if not path or not os.path.isfile(path):
        return
    try:
        if path.endswith(".py"):
            with open(path, "rb") as f:
                ast.parse(f.read(), path)
        elif path.endswith(".json"):
            with open(path, encoding="utf-8") as f:
                json.load(f)
    except (SyntaxError, ValueError) as e:
        complain(f"{os.path.basename(path)} is broken after this edit: {e}")


def when_finished(already_told):
    now = fingerprint()
    last = open(SEEN, encoding="ascii").read() if os.path.exists(SEEN) else ""
    if now == last:
        return
    run = subprocess.run([sys.executable, os.path.join(ROOT, "tests", "run_all.py"), "--quick"], cwd=ROOT,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if run.returncode == 0:
        remember(now)
    elif not already_told:
        complain("The quick tests fail:\n" + run.stdout.decode("utf-8", "replace")[-3000:] +
                 "\nFix the cause. If a red test is expected right now (test written first), tell the owner so.")


def main():
    event = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
    name = event.get("hook_event_name")
    if name == "SessionStart" and not os.path.exists(SEEN):
        remember(fingerprint())
    elif name == "PostToolUse":
        after_edit((event.get("tool_input") or {}).get("file_path"))
    elif name == "Stop":
        when_finished(event.get("stop_hook_active"))


if __name__ == "__main__":
    main()
