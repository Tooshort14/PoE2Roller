"""Makes the content of the project for Linux and Mac (github.com/Tooshort14/RollsOfExile-Linux-Mac) from this one: the same code, its own front
page, nothing for Windows, the Safe edition. Usage: python tools/export_linux_mac.py VERSION FOLDER
VERSION: a test version adds a number (0.20.1.1, 0.20.1.2, ...), so that the testers' copies find the next one."""
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEFT_OUT = re.compile(r"\.(bat|ps1|ico)$|^(claude|\.claude)/|^(CLAUDE\.md|README\.md|README_FIRST\.txt|SCREENSHOTS\.md|requirements\.txt)$|"
                      r"^\.github/workflows/(?!linux-mac-release)|^docs/(linux-mac-readme\.md|screenshots/full_)|"
                      r"^tests/(?!smoke_desktop\.py|run_all\.py)|^test-results/")


def main(version, folder):
    if not re.fullmatch(r"\d+(\.\d+){2,3}", version):
        sys.exit("The version is three or four numbers: 0.20.1.1")
    files = [f for f in subprocess.run(["git", "-C", ROOT, "ls-files"], capture_output=True, text=True).stdout.splitlines() if not LEFT_OUT.search(f)]
    for f in files:
        to = os.path.join(folder, *f.split("/"))
        os.makedirs(os.path.dirname(to), exist_ok=True)
        shutil.copy2(os.path.join(ROOT, *f.split("/")), to)
    shutil.copy2(os.path.join(ROOT, "docs", "linux-mac-readme.md"), os.path.join(folder, "README.md"))
    path = os.path.join(folder, "poe2_roller.py")
    with open(path, encoding="utf-8", newline="") as f:
        text, n = re.subn(r'^APP_VERSION = "[^"]+"', f'APP_VERSION = "{version}"', f.read(), flags=re.M)
    if n != 1:
        sys.exit("APP_VERSION isn't where it was.")
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    for name in ("Start_RollsOfExile.sh", "Start_RollsOfExile.command"):           # the Safe edition needs no library that clicks
        path = os.path.join(folder, name)
        with open(path, encoding="utf-8") as f:
            text = f.read().replace("pyautogui pyperclip", "pyperclip").replace("pyautogui, pyperclip", "pyperclip")
        if "pyautogui" in text:
            sys.exit(f"{name}: pyautogui is still in it")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
    with open(os.path.join(folder, "poe2_edition.py"), "w", encoding="utf-8") as f:
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import make_release_zip as MR
        f.write(MR.SAFE_EDITION)
    print(len(files), "files,", version)


if __name__ == "__main__":
    main(*sys.argv[1:3])
