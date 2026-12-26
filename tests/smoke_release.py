# What players download is whole: the zips have every part of the program, the packed programs are looked into before they are released, and the updaters that are out
# there take every file. Both zips are unpacked and started here with a stand-in for the window (tools/check_build.py --start does it with a real one).
# Run: python tests/smoke_release.py
import glob, os, re, shutil, subprocess, sys, tempfile, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]
sys.dont_write_bytecode = True
import check_build as CB, make_release_zip as MR, poe2_update as UP
ok = 0
def check(good, what):
    global ok
    if not good:
        print("FAIL", what); raise SystemExit(1)
    ok += 1
def read(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8", newline="") as f: return f.read()

# ---- what the program needs follows from the program: also what only another module imports (poe2_lang_mods), or a function
needed = CB.needs()
own = {os.path.basename(p) for p in glob.glob(os.path.join(ROOT, "poe2_*.py"))}
check(own <= set(needed), ("modules that nothing imports: is one left over, or is an import missing?", sorted(own - set(needed))))
check(needed["poe2_lang_mods.py"] == "poe2_lang.py" and needed["data/PoE2_game_mods.json"] == "poe2_lang_mods.py" and "data/pob_engine.zip" in needed, needed)
check(all(os.path.getsize(os.path.join(ROOT, *f.split("/"))) for f in needed), "all of it is here")
pieces = {"poe2_roller.py": "import json, poe2_a as A\ndef later():\n    from poe2_b import x\n", "poe2_a.py": 'FILE = "PoE2_new_list.json"\nNOT = "some PoE2_words.json in a text"', "poe2_b.py": "import poe2_c.d\n"}
check(CB.needs(pieces.get) == {"poe2_roller.py": "the launcher", "poe2_a.py": "poe2_roller.py", "poe2_b.py": "poe2_roller.py", "poe2_c.py": "poe2_b.py", "data/PoE2_new_list.json": "poe2_a.py"}, CB.needs(pieces.get))
check(set(MR.FILES) == {f for f in needed if f.endswith(".py")} | set(CB.BESIDE), "the zips' list is made from it")

# ---- the zips, from the committed files
out = tempfile.mkdtemp()
full, _old, safe, _old = MR.main(out)
check(not CB.wrong_zip(full, False) and not CB.wrong_zip(safe, True), "both are whole")
check(CB.wrong_zip(full, True) and CB.wrong_zip(safe, False), "neither passes as the other edition")
def changed(path, to="changed.zip", **k):
    """The zip once more, with these changes: {file: None (left out) or a function}."""
    to = os.path.join(out, to)
    with zipfile.ZipFile(path) as z, zipfile.ZipFile(to, "w") as o:
        top, names = z.namelist()[0].split("/")[0], [n.split("/", 1)[1] for n in z.namelist()]
        for n in names + [n for n in k if n not in names]:
            change = k.get(n, lambda b: b)
            if change: o.writestr(f"{top}/{n}", change(z.read(f"{top}/{n}") if n in names else b""))
    return to
zips = full, safe
full, safe = (changed(path, f"light{i}.zip", **{n: lambda b: b[:9] for n in needed if n.startswith("data/")}) for i, path in enumerate(zips))          # quicker to change
check(not CB.wrong_zip(full, False) and not CB.wrong_zip(safe, True), "these, too")
for name in sorted(needed) + list(CB.BESIDE):
    said = CB.wrong_zip(changed(full, **{name: None}), False)
    check(f"{name} isn't in it" in said, (name, "is missing", said))
check("poe2_lang.py needs it" in CB.wrong_zip(changed(safe, **{"poe2_lang_mods.py": None}), True), "it says who needs it")
check("empty" in CB.wrong_zip(changed(full, **{"poe2_luck.py": lambda b: b""}), False), "an empty file")
for odd in ("poe2_part2.py", "data/words.txt", "data/sub/x.json", "tool.exe"):          # the updater leaves these out, so they'd be missing after an update
    check("updater" in CB.wrong_zip(changed(full, **{odd: lambda b: b"x = 1"}), False) and odd in CB.wrong_zip(changed(full, **{odd: lambda b: b"x = 1"}), False), odd)
UP.UPDATABLE, usual = re.compile(".*"), UP.UPDATABLE
check("poe2_part2.py" in CB.wrong_zip(changed(full, **{"poe2_part2.py": lambda b: b"x = 1"}), False), "also when only the new updater would take it: the old one does the next update")
UP.UPDATABLE = usual
for name in ("requirements.txt", "Start-RollsOfExile.ps1", "Start_RollsOfExile.command"):
    check(name in CB.wrong_zip(changed(safe, **{name: lambda b: b + b"\npyautogui\n"}), True), f"the library that clicks in Safe's {name}")
check("poe2_edition" in CB.wrong_zip(changed(safe, **{"poe2_edition.py": lambda b: read("poe2_edition.py").encode()}), True), "a Safe zip that can be switched back")

# the program starts from them, in both editions
STAND_IN = """import os, sys, tempfile
__file__ = os.path.join(sys.argv[1], "tests", "smoke_chaos.py")
exec(open(sys.argv[2], encoding="utf-8").read().split("a=m.App()")[0])
assert os.path.dirname(os.path.abspath(m.__file__)) == os.path.abspath(sys.argv[1]), m.__file__
a = m.App()
print("started:", m.APP_NAME, m.APP_VERSION)"""
env = {k: v for k, v in os.environ.items() if k != "POE2ROLLER_EDITION"}
os.environ["POE2ROLLER_EDITION"] = "safe"                     # the switch for tests: a zip is still judged by what is in it
check(not CB.wrong_zip(full, False) and CB.wrong_zip(full, True) and not CB.wrong_zip(safe, True), "the edition of a zip is its own")
for path, name in zip(zips, ("Rolls of Exile", "Rolls of Exile Safe")):
    to = tempfile.mkdtemp()
    with zipfile.ZipFile(path) as z: z.extractall(to)
    app = os.path.join(to, os.listdir(to)[0]); os.makedirs(os.path.join(app, "tests"))
    r = subprocess.run([sys.executable, "-B", "-c", STAND_IN, app, os.path.join(ROOT, "tests", "smoke_chaos.py")], cwd=to, env=env, capture_output=True, text=True)
    check(r.returncode == 0 and f"started: {name} " in r.stdout, (name, r.stdout[-300:], r.stderr[-900:]))
    shutil.rmtree(to)

# ... and the start with a real window (--start) says why a program closes by itself
with zipfile.ZipFile(os.path.join(out, "broken.zip"), "w") as z: z.writestr("RollsOfExile/poe2_roller.py", "import poe2_gone\n")
said = CB.start(os.path.join(out, "broken.zip"))
check("closes by itself" in said and "poe2_gone" in said, said)

# ---- the packed programs: what a build has, and what stops it. PyInstaller only warns (PoE1, 25 Dec 2026: no tkinter, so no window at all)
inside = {f[:-3] if f.endswith(".py") else f for f in needed} | {"tkinter", "tkinter.ttk", "tkinter.filedialog", "pyperclip", "ssl", "pynput", "pynput.keyboard._win32", "pynput.mouse._win32",
                                                               "lupa", "lupa/luajit21.cp312-win_amd64.pyd"} | {f"part{i}" for i in range(100)}
SAFE, FULL = (compile(text, "poe2_edition.py", "exec") for text in (MR.SAFE_EDITION, read("poe2_edition.py")))
wrong = lambda names, edition, safe_: CB.wrong_exe(names, edition, safe_, windows=True)
check(wrong(inside, SAFE, True) == "" == wrong(inside | {"pyautogui"}, FULL, False), ("a good build passes", wrong(inside, SAFE, True), wrong(inside | {"pyautogui"}, FULL, False)))
check(wrong({n.replace("/", "\\") for n in inside}, SAFE, True) == "", "Windows writes the files' names its own way")
for part in sorted(inside - {"lupa"} - {f"part{i}" for i in range(100)}):
    check(part.split("/")[-1].split(".")[0] in wrong(inside - {part}, SAFE, True) or part == "poe2_roller", (part, "is missing", wrong(inside - {part}, SAFE, True)))
check("can't see" in wrong({"poe2_roller"}, SAFE, True), "a file it can't look into isn't released")
for extra in CB.CLICKS: check(extra in wrong(inside | {extra}, SAFE, True) and "Safe" in wrong(inside | {extra}, SAFE, True), f"nor a Safe edition with {extra} in it")
check("pyautogui" in wrong(inside, FULL, False), "nor a Full one that can't click")
check("poe2_edition" in wrong(inside, FULL, True) and "poe2_edition" in wrong(inside | {"pyautogui"}, SAFE, False) and "poe2_edition" in wrong(inside, None, True), "nor one that says it's the other edition")
r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "check_build.py"), changed(full, **{"poe2_luck.py": None}), zips[0]], capture_output=True, text=True)
check(r.returncode == 1 and "changed.zip: NOT RELEASED" in r.stdout and f"{os.path.basename(zips[0])}: complete" in r.stdout, ("one bad file stops all of them", r.stdout, r.stderr))
r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "check_build.py"), os.path.join(out, "gone.exe")], capture_output=True, text=True)
check(r.returncode == 1 and "can't be checked" in r.stdout, ("a file that isn't there", r.stdout))
check(subprocess.run([sys.executable, os.path.join(ROOT, "tools", "check_build.py")], capture_output=True).returncode == 1, "no file at all")

# ---- every way to build uses it, before anything is published
flow = read(".github", "workflows", "build-exe.yml")
steps = re.split(r"\n      - ", flow)
at = lambda word: [i for i, s in enumerate(steps) if word in s]
look, = at("tools/check_build.py")
check(all(f"dist/{f}" in steps[look] for f in ("RollsOfExile.exe", "RollsOfExile-Safe.exe", "RollsOfExile-${{ steps.ver.outputs.v }}.zip", "RollsOfExile-Safe-${{ steps.ver.outputs.v }}.zip")) and "--start" in steps[look],
      ("all four downloads are looked at", steps[look]))
check(max(at("pyinstaller --noconfirm")) < look < at("action-gh-release")[0] and "continue-on-error" not in steps[look] and "steps.ver.outputs.new == 'true'" in steps[look], "after they are built, before they are published, and a bad one stops it")
check(re.search(r"^python tools\\check_build\.py dist\\RollsOfExile\.exe dist\\RollsOfExile-Safe\.exe \|\| goto :fail", read("build_exe.bat"), re.M), "a build by hand")
check("tools/check_build.py --start" in read(".github", "workflows", "windows-test.yml"), "and the try-out on GitHub's Windows machine")
# what players read before they click Update ("What's new" in the app, the release's page): the notes of this very version, on top of the virus scan
version = re.search(r'^APP_VERSION = "([\d.]+)"', read("poe2_roller.py"), re.M).group(1); notes = read("docs", "whats-new.md").replace("\r\n", "\n"); put = next(i for i, x in enumerate(steps) if "docs/whats-new.md" in x)
check(notes.startswith(f"### New in {version}\n") and len(notes) < 3000, ("docs/whats-new.md is about this version, and short", version, notes[:40], len(notes)))
check(at("virus_scan.ps1")[0] < put < at("action-gh-release")[0] and "continue-on-error: true" in steps[put] and "body_path: dist/scan.md" in steps[at("action-gh-release")[0]], "it goes in before the release is published, and can't stop it")
shutil.rmtree(out)
print(ok, "checks passed")
