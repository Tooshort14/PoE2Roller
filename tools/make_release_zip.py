"""Builds the release zips from the committed files: dist/RollsOfExile-<version>.zip (full edition) and
dist/RollsOfExile-Safe-<version>.zip (no automation), each with its .sha256, plus byte-identical copies under the
old names (PoE2Roller-<version>.zip, PoE2Roller-Safe-<version>.zip): apps that still have the updater from before
the rename (0.15.0 and older) only look for those.
Run from the repo: python tools/make_release_zip.py. Attach them to a GitHub release tagged v<version> so the
in-app updater finds them; each edition only downloads its own zip.

The Safe zip differs in four files: poe2_edition.py says EDITION = "safe" (nothing can switch it back), and
requirements.txt and the two launchers leave out pyautogui, the library that presses keys and clicks."""
import hashlib
import os
import shutil
import re
import subprocess
import sys
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_build as CB

OLD_NAME = "PoE2Roller"           # release file name before the rename
FILES = [f for f in CB.needs() if f.endswith(".py")] + list(CB.BESIDE)       # the program's modules follow from its imports, so a new one can't be forgotten


SAFE_EDITION = ('"""This copy is the Safe edition of Rolls of Exile: it never presses a key, clicks or moves the mouse."""\n'
                'EDITION = "safe"\n')


def safe_file(name, blob):
    """The Safe edition's version of a file (unchanged for most)."""
    if name == "poe2_edition.py":
        return SAFE_EDITION.encode()
    if name not in ("requirements.txt", "Start-RollsOfExile.ps1", "Start_RollsOfExile.command"):
        return blob                                     # unchanged, and pictures aren't text
    text = blob.decode("utf-8")
    if name == "requirements.txt":
        text = "".join(l for l in text.splitlines(True) if l.strip().lower() != "pyautogui")
    elif name == "Start-RollsOfExile.ps1":
        text = text.replace('@("pyautogui", "pyperclip", "pynput")', '@("pyperclip", "pynput")')
        text = text.replace("import pyautogui, pyperclip, pynput", "import pyperclip, pynput")
        text = text.replace("pypi.org/simple/pyautogui/", "pypi.org/simple/pyperclip/")
    elif name == "Start_RollsOfExile.command":
        text = text.replace('PACKAGES="pyautogui pyperclip pynput"', 'PACKAGES="pyperclip pynput"')
        text = text.replace("import pyautogui, pyperclip, pynput", "import pyperclip, pynput")
    if "pyautogui" in text:
        sys.exit(f"{name}: pyautogui is still in the Safe edition's copy")
    return text.encode("utf-8")


def main(out_dir=None):
    src = open(os.path.join(ROOT, "poe2_roller.py"), encoding="utf-8").read()
    version = re.search(r'APP_VERSION = "([^"]+)"', src).group(1)
    committed = subprocess.run(["git", "-C", ROOT, "ls-tree", "-r", "--name-only", "HEAD"], capture_output=True, text=True).stdout.splitlines()
    blobs = {f: subprocess.run(["git", "-C", ROOT, "show", f"HEAD:{f}"], capture_output=True).stdout
             for f in committed if re.match(r"poe2_\w+\.py$|data/", f) or f in CB.BESIDE}
    needed = CB.needs(lambda f: blobs[f].decode("utf-8") if f in blobs else None)
    missing = [f"{f} ({who} needs it)" for f, who in needed.items() if f not in blobs] + [f for f in CB.BESIDE if f not in blobs]
    if missing:
        sys.exit(f"Not committed: {missing}")
    files = [f for f in needed if f.endswith(".py")] + list(CB.BESIDE) + sorted(f for f in blobs if f.startswith("data/"))
    out_dir = out_dir or os.path.join(ROOT, "dist")
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    for name, top, convert in ((f"RollsOfExile-{version}.zip", "RollsOfExile", lambda f, b: b),
                               (f"RollsOfExile-Safe-{version}.zip", "RollsOfExile-Safe", safe_file)):
        path = os.path.join(out_dir, name)
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            for f in files:
                info = zipfile.ZipInfo(f"{top}/{f}", date_time=time.localtime()[:6])
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = (0o755 if f.endswith(".command") else 0o644) << 16   # Mac launcher runnable
                z.writestr(info, convert(f, blobs[f]))
        problem = CB.wrong_zip(path, convert is safe_file)
        if problem:
            os.remove(path)
            sys.exit(f"{name}: {problem}. Nothing is released.")
        sha = hashlib.sha256(open(path, "rb").read()).hexdigest()
        with open(path + ".sha256", "w") as fh:
            fh.write(f"{sha}  {os.path.basename(path)}\n")
        print(path, os.path.getsize(path), "bytes,", len(files), "files, sha256", sha)
        paths.append(path)
        old = os.path.join(out_dir, name.replace("RollsOfExile", OLD_NAME, 1))   # the bridge copy
        shutil.copyfile(path, old)
        with open(old + ".sha256", "w") as fh:
            fh.write(f"{sha}  {os.path.basename(old)}\n")
        paths.append(old)
    return paths


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
