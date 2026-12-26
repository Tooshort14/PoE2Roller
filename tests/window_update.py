"""The updater on a real Windows: after an update the app comes back, whatever its folder and its file are called. Small stand-ins play the old and the new
version; the helper, the launcher and Windows' own command window and PowerShell are the real ones. Everything happens in a new folder among the temporary
files: nothing is installed or downloaded, and the player's own app and settings aren't touched. A few black windows come and go.

    python tests/window_update.py          (one to two minutes; tests/smoke_update.py has what can be tested on any computer)"""
import importlib.util
import io
import os
import shutil
import subprocess
import sys
import tempfile
import time
import venv
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
import poe2_update as UP

if os.name != "nt":
    print("Only on Windows: nothing tried.")
    raise SystemExit(0)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")          # a Windows console can't write every one of the names

NAMES = ("Rolls", "Rolls of Exile", "M\u00fcller", "\ud64d\uae38\ub3d9", "\u0420\u043e\u043b\u043b\u044b", "Rolls (1)", "Tom & Co", "Tom&Co", "100% Rolls", "%TEMP%", "Rolls^2", "Ready!", "It's mine",
         "a;b, c=d", "[PoE2] Rolls", "Rolls [1]", "#1 $HOME `n @{x}", "\U0001f3b2 dice")
BACK = "came back.txt"
NOTE = f"import os, sys\nwith open(os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), {BACK!r}), 'a', encoding='utf-8') as f: f.write("
failed = []


def program(path, code):
    """A small .exe that runs this code: the beginning of the .exe files that pip makes, and the code behind it."""
    start = os.path.join(os.path.dirname(importlib.util.find_spec("pip").origin), "_vendor", "distlib", "w64.exe")
    box = io.BytesIO()
    with zipfile.ZipFile(box, "w") as z:
        z.writestr("__main__.py", code)
    with open(start, "rb") as f:
        data = f.read() + b'#!"' + os.path.join(os.path.dirname(sys.executable), "pythonw.exe").encode("utf-8") + b'"\n' + box.getvalue()
    with open(path, "wb") as f:
        f.write(data)
    return data


def came_back(folder):
    try:
        with open(os.path.join(folder, BACK), encoding="utf-8") as f:
            return f.read().split("\n")[:-1]
    except OSError:
        return []


def wait(folders, seconds):
    end = time.time() + seconds
    while time.time() < end and not all(map(came_back, folders)):
        time.sleep(0.5)
    time.sleep(1.5)                                             # nothing more may come, and the helpers tidy up


def result(top, folder, good, more):
    """One line for each folder. A network folder is only told: Windows can ask there whether a program from the network may start."""
    far = not folder.startswith(top)
    what = "a network folder" if far else folder[len(top):].lstrip("\\")
    print(f"  {'ok    ' if good else 'no    ' if far else 'FAILED'}  {what}  {'' if good else more}".rstrip(), flush=True)
    if not good and not far:
        failed.append(what)


def places(top):
    """The folders to try, and one that is reached over the network where Windows allows that (as an administrator)."""
    out = [os.path.join(top, n) for n in NAMES]
    share = "\\\\localhost\\" + top[0] + "$" + top[2:]
    if os.path.isdir(share):
        out.append(os.path.join(share, "Net & (1)"))
    else:
        print("  (a network folder can't be tried here)")
    for f in out:
        os.makedirs(f)
    return out


def single_file(top):
    print("The single file: the new version is downloaded, the app closes, and then")
    old_code = "import sys, time\nif sys.argv[1:]: time.sleep(4); sys.exit()\n" + NOTE + "'old\\n')\n"          # still open while the helper tries to replace it
    tries = []
    for i, folder in enumerate(places(top)):
        old, new = os.path.join(folder, ("RollsOfExile.exe", "RollsOfExile (1).exe", "M\u00fcller & 50%.exe")[i % 3]), os.path.join(folder, "RollsOfExile.update.exe")
        program(old, old_code)
        tries.append((folder, old, new, program(new, NOTE + "'new\\n')\n")))
    stuck = os.path.join(top, "Can't be replaced (1)")          # no new file: the old version has to open again
    os.makedirs(stuck)
    program(os.path.join(stuck, "RollsOfExile.exe"), old_code)
    tries.append((stuck, os.path.join(stuck, "RollsOfExile.exe"), os.path.join(stuck, "RollsOfExile.update.exe"), None))
    for folder, old, new, data in tries:
        subprocess.Popen([old, "still open"])
        UP.swap_exe(new, old)
    wait([t[0] for t in tries], 100)
    for folder, old, new, data in tries:
        got = came_back(folder)
        with open(old, "rb") as f:
            there = f.read()
        left = [n for n in os.listdir(folder) if n not in (BACK, os.path.basename(old))]
        good = got == (["new"] if data else ["old"]) and (not data or there == data) and not left
        result(top, folder, good, f"came back: {got or 'NOTHING'}, left behind: {left}")


def folder_version(top, user):
    """The real launcher. Its Python folder is made here with stand-ins for the libraries, so that it has nothing to download."""
    print("The folder version: the files are replaced, the app closes, and then the launcher")
    try:
        said = subprocess.run(["powershell", "-NoProfile", "-Command", "1+1"], capture_output=True, text=True, timeout=60).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        said = ""
    if said != "2":
        return print("  (no PowerShell here: NOT tried)")
    local = os.path.join(user, "AppData", "Local")
    made = os.path.join(local, "PoE2Roller", "venv")
    venv.create(made, system_site_packages=True, with_pip=False)
    for name in ("pyautogui", "pyperclip", "pynput", "lupa"):
        with open(os.path.join(made, "Lib", "site-packages", name + ".py"), "w") as f:
            f.write("# a stand-in\n")
    os.environ["LOCALAPPDATA"] = local
    os.environ["PATH"] = os.path.dirname(sys.executable) + ";" + os.environ["PATH"]          # the launcher finds a Python, so it doesn't ask to get one
    folders = places(top)
    for folder in folders:
        for name in ("Start_RollsOfExile.bat", "Start-RollsOfExile.ps1"):
            shutil.copy(os.path.join(ROOT, name), folder)
        with open(os.path.join(folder, "poe2_roller.py"), "w", encoding="utf-8") as f:
            f.write(NOTE + "os.getcwd() + '\\n' + sys.executable + '\\n')\n")
    for i in range(0, len(folders), 4):                         # a few at a time: each one starts PowerShell and Python
        for folder in folders[i:i + 4]:
            UP.restart_script(os.path.join(folder, "poe2_roller.py"))
        wait(folders[i:i + 4], 90)
    for folder in folders:
        got = came_back(folder)
        # its first line: the folder it was started in, which can't be one with [ or ] in its name
        good = len(got) == 2 and ("[" in folder or os.path.normcase(got[0]) == os.path.normcase(folder)) and os.path.normcase(got[1]).startswith(os.path.normcase(made))
        result(top, folder, good, f"came back: {got or 'NOTHING'}")


def end_what_hangs(name):
    """Nothing of this test may stay open on somebody's screen: ends the programs that have its folder in their command line, and what they started."""
    look = ("$all = Get-CimInstance Win32_Process; $mine = @($all | Where-Object { $_.CommandLine -like '*" + name + "*' -and $_.ProcessId -ne $PID -and $_.ProcessId -ne " + str(os.getpid()) + " }); "
            "for ($i = 0; $i -lt $mine.Count; $i++) { $mine += @($all | Where-Object { $_.ParentProcessId -eq $mine[$i].ProcessId }) }; "
            "$mine | ForEach-Object { $_.Name; Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }")
    try:
        ended = subprocess.run(["powershell", "-NoProfile", "-Command", look], capture_output=True, text=True, errors="replace", timeout=90).stdout.split()
        if ended:
            print(f"  still open at the end, now ended: {', '.join(ended[:8])}{' ...' if len(ended) > 8 else ''}")
    except (OSError, subprocess.TimeoutExpired):
        pass


base = os.path.realpath(tempfile.mkdtemp(prefix="rolls_update_"))
try:
    if "folder" not in sys.argv[1:]:                             # window_update.py folder: only the launcher's part
        single_file(os.path.join(base, "exe"))
    folder_version(os.path.join(base, "zip"), os.path.join(base, "J\u00fcrgen & Co 50% (2)"))
finally:
    end_what_hangs(os.path.basename(base))
    time.sleep(1)
    shutil.rmtree(base, ignore_errors=True)
print(f"{len(failed)} FAILED: {failed}" if failed else "All of them came back.")
raise SystemExit(1 if failed else 0)
