"""Stops a release when a part of the program is missing in a download. PyInstaller only warns when it leaves something out, a list of files can miss a new one,
and the updater hands a release to every player: a copy that doesn't start can't even update itself again. (On 25 Dec 2026 the zip lacked poe2_lang_mods.py, which
only poe2_lang.py imports: nobody with the folder version could have started the next update. PoE1's build has the same check since its 52eb1f7.)

What has to be in it isn't listed here: it follows the program, from poe2_roller.py through everything that is imported, and the data files the code names.

    python tools/check_build.py dist/RollsOfExile.exe dist/RollsOfExile-Safe.exe dist/RollsOfExile-1.2.3.zip ...
    python tools/check_build.py --start dist/RollsOfExile-1.2.3.zip ...          also unpacks each zip and starts the app from it (needs its libraries)

"Safe" in a file's name: it's checked as the Safe edition. tools/make_release_zip.py, build-exe.yml and build_exe.bat use this."""
import ast
import functools
import os
import re
import subprocess
import sys
import tempfile
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import poe2_update as UP

MAIN = "poe2_roller.py"
DATA = re.compile(r"PoE2_\w+\.(json|csv)|pob_\w+\.zip|RollsOfExile(_\d+)?\.png")          # what the program's own data files are called
BESIDE = ("Start_RollsOfExile.bat", "Start-RollsOfExile.ps1", "Start_RollsOfExile.command", "README_FIRST.txt", "README.md", "LICENSE", "requirements.txt")
CLICKS = ("pyautogui", "pymsgbox", "pytweening", "pyscreeze", "mouseinfo", "pygetwindow")       # the library that presses keys and clicks, and what comes with it
# The version that players have does the next update. This is what the updaters from 0.21.0 to 0.23.0 take: a file with another kind of name would stay
# behind. It needs a release in between whose updater knows it; only then may this line change.
OUT_THERE = re.compile(r"(poe2_[a-z_]+\.py|data/[A-Za-z0-9_.-]+\.(json|csv|png|zip)|fonts/[A-Za-z0-9_.-]+\.(ttf|txt)|Start_RollsOfExile\.(bat|command|sh)|"
                       r"Start-RollsOfExile\.ps1|README_FIRST\.txt|README\.md|LICENSE|requirements\.txt)")


def here(name):
    """The text of a file in this folder, or None."""
    try:
        with open(os.path.join(ROOT, *name.split("/")), encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


@functools.lru_cache(maxsize=None)
def _names(text):
    """The poe2_ modules that a module imports (also inside a function), and the data files it names."""
    out = []
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            out += [a.name.split(".")[0] + ".py" for a in node.names if a.name.startswith("poe2_")]
        elif isinstance(node, ast.ImportFrom) and (node.module or "").startswith("poe2_"):
            out.append(node.module.split(".")[0] + ".py")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and DATA.fullmatch(node.value):
            out.append("data/" + node.value)
    return tuple(dict.fromkeys(out))


def needs(read=here):
    """{file: the module that needs it}: poe2_roller.py, everything that is imported on the way, and the data files. read(name) gives a module's text, or None
    when there is no such file."""
    out, todo = {MAIN: "the launcher"}, [MAIN]
    while todo:
        module = todo.pop()
        for name in _names(read(module) or ""):
            if name not in out:
                out[name] = module
                todo += [name] * name.endswith(".py")
    return out


def _missing(needed, inside):
    return ", ".join(f"{name} isn't in it ({who} needs it)" for name, who in sorted(needed.items()) if name not in inside)


def _edition(code, safe):
    """Is this poe2_edition.py (compiled) the right one? Safe's only knows the word "safe", so nothing can switch it back."""
    words = {c for c in code.co_consts if c in ("safe", "full")} if code else set()
    return "" if words == ({"safe"} if safe else {"safe", "full"}) else f"its poe2_edition.py is the other edition's {sorted(words)}"


def wrong_zip(path, safe):
    """What keeps a zip from being released, in words; "" when nothing does."""
    with zipfile.ZipFile(path) as z:
        inside = {n.split("/", 1)[-1]: n for n in z.namelist() if not n.endswith("/")}
        text = lambda name: z.read(inside[name]).decode("utf-8") if name in inside else None
        problem = _missing(dict(needs(text), **dict.fromkeys(BESIDE, "every player")), inside)
        if problem:
            return problem
        empty = [n for n, full in inside.items() if not z.getinfo(full).file_size]
        if empty:
            return f"these files are empty: {empty}"
        taken = UP.zip_files(path)
        left = sorted(n for n in inside if n not in taken or not OUT_THERE.fullmatch(n))
        if left:
            return f"the updater wouldn't take these files, so they would be missing after an update: {left}"
        problem = _edition(compile(text("poe2_edition.py"), "poe2_edition.py", "exec"), safe)
        if problem:
            return problem
        clicks = [n for n in ("requirements.txt", "Start-RollsOfExile.ps1", "Start_RollsOfExile.command") if "pyautogui" in text(n)]
        if bool(clicks) == safe:
            return f"the library that clicks is in {clicks}" if safe else "the library that clicks isn't in its launchers"
    return ""


def in_exe(path):
    """(the names of everything that is packed into a single-file program, its poe2_edition)."""
    from PyInstaller.archive.readers import CArchiveReader
    exe, edition = CArchiveReader(path), None
    names = set(exe.toc)
    for part in exe.toc:
        if part.lower().endswith(".pyz"):
            modules = exe.open_embedded_archive(part)
            names |= set(modules.toc)
            if "poe2_edition" in modules.toc:
                edition = modules.extract("poe2_edition")
    return names, edition


def wrong_exe(names, edition, safe, windows=os.name == "nt"):
    """What keeps a single-file program from being released, in words; "" when nothing does. names, edition: see in_exe."""
    inside = {n.replace("\\", "/") for n in names}
    if len(inside) < 100 or "poe2_roller" not in inside:
        return f"can't see what is in it ({len(inside)} names)"
    needed = {n[:-3] if n.endswith(".py") else n: who for n, who in needs().items()}
    system = "win32" if windows else "xorg"
    needed.update(dict.fromkeys(("tkinter", "tkinter.ttk", "tkinter.filedialog"), "every window"))
    needed.update(dict.fromkeys(("pyperclip", "ssl", "pynput", f"pynput.keyboard._{system}", f"pynput.mouse._{system}"), MAIN))
    if not safe:
        needed["pyautogui"] = MAIN
    problem = _missing(needed, inside)
    if problem:
        return problem
    if not any(re.match(r"lupa[./]luajit21\b", n) for n in inside):
        return "lupa.luajit21 isn't in it (the damage check needs it)"
    clicks = sorted(n for n in inside if n.split(".")[0].split("/")[0].lower() in CLICKS)
    if safe and clicks:
        return f"what clicks got into the Safe edition: {clicks[:5]}"
    return _edition(edition, safe)


def _windows():
    """{a window: its title} of every window of this app that can be seen. Only Windows says it."""
    if os.name != "nt":
        return {}
    import ctypes
    from ctypes import wintypes as W
    found, u = {}, ctypes.WinDLL("user32")
    kind = ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    u.GetWindowTextW.argtypes, u.IsWindowVisible.argtypes, u.EnumWindows.argtypes = [W.HWND, W.LPWSTR, ctypes.c_int], [W.HWND], [kind, W.LPARAM]

    def look(window, _):
        title = ctypes.create_unicode_buffer(200)
        u.GetWindowTextW(window, title, 200)
        if u.IsWindowVisible(window) and title.value.startswith("Rolls of Exile"):
            found[window] = title.value
        return True
    u.EnumWindows(kind(look), 0)
    return found


def start(path, seconds=60):
    """Unpacks a zip into a new folder and starts the app from it: its window has to come within this time, and stay. What went wrong, in words, or "". The app
    gets no way to the internet meanwhile."""
    with tempfile.TemporaryDirectory(prefix="rolls_start_", ignore_cleanup_errors=True) as folder:
        with zipfile.ZipFile(path) as z:
            z.extractall(folder)
            app = os.path.join(folder, z.namelist()[0].split("/")[0])
        said, env = os.path.join(folder, "said.txt"), {k: v for k, v in os.environ.items() if k.upper() != "NO_PROXY"}
        env.update(HTTP_PROXY="http://127.0.0.1:9", HTTPS_PROXY="http://127.0.0.1:9", http_proxy="http://127.0.0.1:9", https_proxy="http://127.0.0.1:9")
        env.pop("POE2ROLLER_EDITION", None)
        before = _windows()                                       # the player's own app can be open
        with open(said, "w") as out:
            p = subprocess.Popen([sys.executable, "-B", os.path.join(app, MAIN)], cwd=app, env=env, stdout=out, stderr=out)
            end, window = time.time() + seconds, os.name != "nt"       # elsewhere it only counts that the program is still there after a while
            stay = 8 if window is False else 15
            while p.poll() is None and time.time() < end:
                time.sleep(1)
                if not window and set(_windows()) - set(before):
                    window = True
                if window and stay:
                    end, stay = time.time() + stay, 0
            gone = p.poll()
            if gone is None:
                p.terminate()
                p.wait(30)
        with open(said, encoding="utf-8", errors="replace") as f:
            words = f.read().strip()
        log = os.path.join(app, "errors.log")
        if os.path.exists(log):
            with open(log, encoding="utf-8", errors="replace") as f:
                words += "\n" + f.read().strip()
    if gone is not None:
        return f"it closes by itself ({gone}): {words[-600:]}"
    if not window:
        return f"no window after {seconds} seconds. {words[-600:]}"
    return f"it starts, but with errors: {words[-600:]}" if "Traceback" in words else ""


def main(args):
    sys.stdout.reconfigure(errors="replace")                     # what a program said when it stopped can have any letter
    bad = 0
    for path in [a for a in args if a != "--start"]:
        name = os.path.basename(path)
        safe = "safe" in name.lower()
        try:
            problem = wrong_zip(path, safe) if name.lower().endswith(".zip") else wrong_exe(*in_exe(path), safe)
            if not problem and "--start" in args and name.lower().endswith(".zip"):
                problem = start(path)
        except Exception as e:                                   # a file that can't be looked into isn't released either
            problem = f"it can't be checked: {type(e).__name__}: {e}"
        print(f"{name}: {'NOT RELEASED: ' + problem if problem else 'complete, ' + ('Safe' if safe else 'Full') + ' edition' + (', and it starts' if '--start' in args else '')}")
        bad += bool(problem)
    if len(args) == ("--start" in args):
        sys.exit("Which file?")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
