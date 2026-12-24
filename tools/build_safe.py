"""Builds the Safe edition for the computer this runs on, in dist/, each file with its .sha256:
    Linux   RollsOfExile-Safe-Linux       one program file
    Mac     RollsOfExile-Safe-Mac.zip     an app (for the Macs the game runs on: Apple's own chips)
Needs: pip install pyperclip pynput lupa pyinstaller (and pillow on a Mac, for the icon). Usage: python tools/build_safe.py

It works on a copy, where poe2_edition.py says "safe", and stops if the library that presses keys and clicks got in. Windows' files are
built by .github/workflows/build-exe.yml."""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]
import make_release_zip as MR
import poe2_update as UP

MAC = sys.platform == "darwin"
CLICKS = ("pyautogui", "pymsgbox", "pytweening", "pyscreeze", "mouseinfo", "pygetwindow")


def main():
    name = UP.exe_name("safe")
    if sys.platform.startswith("win") or not name:
        sys.exit("This is for Linux and Mac.")
    dist = os.path.join(ROOT, "dist")
    os.makedirs(dist, exist_ok=True)
    work = tempfile.mkdtemp()
    try:
        src = os.path.join(work, "src")
        os.makedirs(src)
        for f in MR.FILES:
            if f.endswith(".py"):
                shutil.copy(os.path.join(ROOT, f), src)
        for d in ("data", "fonts"):
            shutil.copytree(os.path.join(ROOT, d), os.path.join(src, d))
        with open(os.path.join(src, "poe2_edition.py"), "w", encoding="utf-8") as f:
            f.write(MR.SAFE_EDITION)
        system = "darwin" if MAC else "xorg"
        cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--noupx", "--distpath", os.path.join(work, "out"),
               "--workpath", os.path.join(work, "tmp"), "--specpath", work, "--add-data", os.path.join(src, "data") + ":data",
               "--add-data", os.path.join(src, "fonts") + ":fonts",
               "--hidden-import", f"pynput.keyboard._{system}", "--hidden-import", f"pynput.mouse._{system}", "--hidden-import", "lupa.luajit21"]
        cmd += [x for m in ("lua51", "lua52", "lua53", "lua54", "lua55", "luajit20", "tests") for x in ("--exclude-module", "lupa." + m)]
        cmd += [x for m in CLICKS + ("PIL",) for x in ("--exclude-module", m)]           # PIL: only here for a Mac's icon
        if MAC:
            cmd += ["--windowed", "--name", "Rolls of Exile Safe", "--icon", os.path.join(src, "data", "RollsOfExile.png"),
                    "--osx-bundle-identifier", "io.github.tooshort14.rollsofexile.safe"]
            cmd += [x for m in ("AppKit", "Foundation", "Quartz", "CoreText") for x in ("--hidden-import", m)]
        else:
            cmd += ["--onefile", "--name", name, "--collect-submodules", "Xlib", "--exclude-module", "evdev"]
        subprocess.run(cmd + [os.path.join(src, "poe2_roller.py")], check=True, cwd=work)
        with open(os.path.join(work, "tmp", name if not MAC else "Rolls of Exile Safe", "PYZ-00.toc"), encoding="utf-8") as f:
            inside = f.read()
        if "poe2_ears" not in inside or any(f"'{m}" in inside.lower() for m in CLICKS):
            sys.exit("The list of what's inside is wrong: a part of the app is missing, or the library that clicks got in.")
        path = os.path.join(dist, name)
        if os.path.exists(path):
            os.remove(path)
        if MAC:
            subprocess.run(["ditto", "-c", "-k", "--keepParent", os.path.join(work, "out", "Rolls of Exile Safe.app"), path], check=True)
        else:
            shutil.copy(os.path.join(work, "out", name), path)
            os.chmod(path, 0o755)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    with open(path, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    with open(path + ".sha256", "w") as f:
        f.write(f"{sha}  {name}\n")
    print(path, os.path.getsize(path), "bytes, sha256", sha)


if __name__ == "__main__":
    main()
