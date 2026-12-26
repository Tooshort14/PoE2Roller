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
OLD_NAME = "PoE2Roller"           # release file name before the rename
FILES = ["poe2_roller.py", "poe2_affixes.py", "poe2_tools.py", "poe2_update.py", "poe2_trade.py", "poe2_alerts.py",
         "poe2_craftlog.py", "poe2_market.py", "poe2_prices.py", "poe2_clientlog.py", "poe2_calib.py", "poe2_filter.py", "poe2_build.py", "poe2_lang.py", "poe2_lang_mods.py", "poe2_search.py", "poe2_shop.py", "poe2_overlay.py", "poe2_vaal.py", "poe2_guide.py", "poe2_luck.py", "poe2_pobcraft.py", "poe2_appraise.py", "poe2_regex.py", "poe2_bench.py", "poe2_voice.py", "poe2_trust.py", "poe2_keys.py", "poe2_desktop.py", "poe2_ears.py", "poe2_engine.py", "poe2_why.py", "poe2_upgrades.py", "poe2_fast.py",
         "poe2_edition.py", "Start_RollsOfExile.bat", "Start-RollsOfExile.ps1", "Start_RollsOfExile.command", "README_FIRST.txt", "README.md",
         "LICENSE", "requirements.txt"]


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
    tracked = subprocess.run(["git", "-C", ROOT, "ls-files"], capture_output=True, text=True).stdout.split()
    files = [f for f in FILES if f in tracked] + sorted(f for f in tracked if f.startswith("data/"))
    missing = [f for f in FILES if f not in tracked]
    if missing:
        sys.exit(f"Not committed: {missing}")
    out_dir = out_dir or os.path.join(ROOT, "dist")
    os.makedirs(out_dir, exist_ok=True)
    blobs = {f: subprocess.run(["git", "-C", ROOT, "show", f"HEAD:{f}"], capture_output=True).stdout for f in files}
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
