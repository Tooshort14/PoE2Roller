# Rename to Rolls of Exile (2026-12-20): the new name everywhere players look, the hidden settings folder kept, and
# a bridge so apps that still have the old updater keep finding their updates (old-named copies of every release
# file), while the new updater prefers the new names and repository and falls back to the old ones.
# Run: python tests/smoke_rename.py
import os, re, json, zipfile, tempfile, subprocess, importlib.util
from unittest import mock
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
ok = 0


def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import poe2_update as UP, poe2_alerts as AL, poe2_luck as LK, poe2_filter as FL, poe2_tools as TL

# ---- the name players see
check(m.APP_NAME == "Rolls of Exile", m.APP_NAME)
check(m.TAGLINE == "Your crafting buddy for PoE2.", m.TAGLINE)
check(m.FORMERLY == "Formerly PoE2 Roller", m.FORMERLY)
src = open(os.path.join(ROOT, "poe2_roller.py"), encoding="utf-8").read()
home = src[src.index("    def _home_hero(self):"):src.index("    def _home_tile(")]
check("TAGLINE" in home and "FORMERLY" in home, "Home shows the tagline and the old name")
for f in ("README.md", "README_FIRST.txt"):
    t = open(os.path.join(ROOT, f), encoding="utf-8").read()
    check(t.lstrip().startswith(("# Rolls of Exile", "Rolls of Exile")) and "Formerly PoE2 Roller" in t, f)
    check("RollsOfExile.exe" in t and "Start_RollsOfExile.bat" in t, f"{f}: new file names")
check(AL.APP_NAME == "Rolls of Exile" and AL.APP_ID == "RollsOfExile.Alerts", (AL.APP_NAME, AL.APP_ID))
check(LK.APP_LINE.startswith("Rolls of Exile") and "github.com/Tooshort14/RollsOfExile" in LK.APP_LINE, LK.APP_LINE)
check(TL.issue_url("t", "b").startswith("https://github.com/Tooshort14/RollsOfExile/issues/new"), "issue link")
check(FL.SUFFIX == " + RollsOfExile", FL.SUFFIX)
d = tempfile.mkdtemp()
for n in ("Mine.filter", "Mine + PoE2Roller.filter", "Mine + RollsOfExile.filter"):
    open(os.path.join(d, n), "w").write("Show\n")
check(FL.list_filters(d) == ["Mine"], ("old and new copies are not offered as a base", FL.list_filters(d)))
old_block = FL.OLD_MARKS[0] + "\nShow\n    BaseType == \"X\"\n" + FL.OLD_MARKS[1] + "\n"
check(FL.strip_block((old_block + "Show\n    Rarity Unique\n").encode()) == b"Show\n    Rarity Unique\n", "an old block is replaced")
src_fl = src[src.index("    def _fl_write(self):"):src.index("    def _log_start(self")]
check("FL.OLD_SUFFIX" in src_fl and "delete it" in src_fl and "os.remove" not in src_fl,
      "the old filter copy is pointed out, never deleted")
# no "PoE2 Roller" left where players can see it (docstrings and the hidden folder names don't count)
left = []
for f in sorted(os.listdir(ROOT)):
    if f.startswith("poe2_") and f.endswith(".py"):
        for i, line in enumerate(open(os.path.join(ROOT, f), encoding="utf-8"), 1):
            code = line.split("#")[0]
            if re.search(r'["\'][^"\']*PoE2 ?Roller', code) and "FORMERLY" not in code and "OLD_" not in code \
                    and 'os.path.join(DK.data_base(), "PoE2Roller")' not in code:       # the hidden settings folder (below)
                left.append(f"{f}:{i}: {line.strip()[:90]}")
check(not left, left)
# the hidden settings folder keeps its name, so nobody's settings move
check(re.search(r'folder = os\.path\.join\(DK\.data_base\(\), "PoE2Roller"\)', src), "settings folder unchanged")

# ---- launchers: new names in the repo; the old ones are still recognised (installs that haven't updated)
for n in ("Start_RollsOfExile.bat", "Start-RollsOfExile.ps1", "Start_RollsOfExile.command"):
    check(os.path.exists(os.path.join(ROOT, n)), n)
bat = open(os.path.join(ROOT, "Start_RollsOfExile.bat"), encoding="utf-8").read()
check("Start-RollsOfExile.ps1" in bat, bat)
ps = open(os.path.join(ROOT, "Start-RollsOfExile.ps1"), encoding="utf-8").read()
check('Join-Path $env:LOCALAPPDATA "PoE2Roller"' in ps and '"Rolls of Exile"' in ps, "launcher: hidden folder kept")
for n in ("Start_RollsOfExile.bat", "Start-RollsOfExile.ps1", "Start_RollsOfExile.command", "Start_PoE2Roller.bat",
          "Start-PoE2Roller.ps1", "Start_PoE2Roller.command", "data/RollsOfExile.png", "data/RollsOfExile_64.png",
          "poe2_luck.py", "README.md"):
    check(UP.UPDATABLE.match(n), f"an update may write {n}")
check(not UP.UPDATABLE.match("poe2_roller_config.json") or "poe2_roller_config.json" in UP.NEVER, "settings never")
started = []
with mock.patch.object(UP.os.path, "exists", lambda p: p.endswith(("Start_RollsOfExile.bat", "Start_PoE2Roller.bat"))), \
        mock.patch.object(UP.subprocess, "Popen", lambda args, **k: started.append(args)), \
        mock.patch.object(UP.os, "name", "nt"):
    UP.restart_script(os.path.join(tempfile.gettempdir(), "x", "poe2_roller.py"))
check(started and started[0].endswith("\\Start_RollsOfExile.bat"), ("restart uses the new launcher", started))
started.clear()
with mock.patch.object(UP.os.path, "exists", lambda p: p.endswith("Start_PoE2Roller.bat")), \
        mock.patch.object(UP.subprocess, "Popen", lambda args, **k: started.append(args)), \
        mock.patch.object(UP.os, "name", "nt"):
    UP.restart_script(os.path.join(tempfile.gettempdir(), "x", "poe2_roller.py"))
check(started and started[0].endswith("\\Start_PoE2Roller.bat"), ("an old install's launcher still works", started))

# ---- updater: new repository first, the old one when the new one isn't there; new file names first
check(UP.GITHUB_REPO == "Tooshort14/RollsOfExile" and UP.OLD_REPO == "Tooshort14/PoE2Roller", UP.GITHUB_REPO)
NEW = ("RollsOfExile.exe", "RollsOfExile-9.9.9.zip", "RollsOfExile-Safe.exe", "RollsOfExile-Safe-9.9.9.zip")
OLD = ("PoE2Roller.exe", "PoE2Roller-9.9.9.zip", "PoE2Roller-Safe.exe", "PoE2Roller-Safe-9.9.9.zip")


def release(names):
    return {"tag_name": "v9.9.9", "body": "", "html_url": "u", "assets": [
        {"name": n, "browser_download_url": "https://x/" + n} for f in names for n in (f, f + ".sha256")]}


class R:
    def __init__(s, data): s.data = data
    def __enter__(s): return s
    def __exit__(s, *a): pass
    def read(s): return json.dumps(s.data).encode()


asked = []


def fake_get(rel, missing=()):
    def get(url, timeout=12):
        asked.append(url)
        if any(f"/repos/{r}/" in url for r in missing):
            raise UP.urllib.error.HTTPError(url, 404, "Not Found", {}, None)
        return R(rel)
    return get


with mock.patch.object(UP, "_get", fake_get(release(NEW + OLD))):
    full, safe = UP.fetch_latest_release(platform="win32"), UP.fetch_latest_release(edition="safe", platform="win32")
check(full["exe_url"].endswith("/RollsOfExile.exe") and full["zip_url"].endswith("/RollsOfExile-9.9.9.zip")
      and full["zip_sha"].endswith("/RollsOfExile-9.9.9.zip.sha256"), full)
check(safe["exe_url"].endswith("/RollsOfExile-Safe.exe") and safe["zip_url"].endswith("/RollsOfExile-Safe-9.9.9.zip"),
      safe)
check("/repos/Tooshort14/RollsOfExile/" in asked[0], asked)
with mock.patch.object(UP, "_get", fake_get(release(OLD))):
    full, safe = UP.fetch_latest_release(platform="win32"), UP.fetch_latest_release(edition="safe", platform="win32")
check(full["exe_url"].endswith("/PoE2Roller.exe") and safe["zip_url"].endswith("/PoE2Roller-Safe-9.9.9.zip"),
      "an old-named release still works")
with mock.patch.object(UP, "_get", fake_get(release(NEW[:2] + OLD[:2]))):
    safe = UP.fetch_latest_release(edition="safe", platform="win32")
check(safe["exe_url"] is None and safe["zip_url"] is None, "Safe never takes the full files, old or new name")
asked.clear()
with mock.patch.object(UP, "_get", fake_get(release(OLD), missing=("Tooshort14/RollsOfExile",))):
    full = UP.fetch_latest_release(platform="win32")
check(full and full["version"] == "9.9.9" and any("/repos/Tooshort14/PoE2Roller/" in u for u in asked),
      ("before the repository is renamed the old one answers", asked))
with mock.patch.object(UP, "_get", fake_get(release(OLD), missing=("Tooshort14/RollsOfExile", "Tooshort14/PoE2Roller"))):
    check(UP.fetch_latest_release(platform="win32") is None, "no release anywhere: quiet")
# what the OLD updater (v0.15.0 and before) looks for: it must still match the bridge copies
OLD_ZIP_RE = re.compile(r"^PoE2Roller-[\d.]+\.zip$", re.I)
OLD_SAFE_RE = re.compile(r"^PoE2Roller-Safe-[\d.]+\.zip$", re.I)

# ---- release files: new names, plus byte-identical old-named copies for apps that haven't updated yet
spec = importlib.util.spec_from_file_location("mrz", os.path.join(ROOT, "tools", "make_release_zip.py"))
mrz = importlib.util.module_from_spec(spec); spec.loader.exec_module(mrz)
# every module the app imports is in the zip, also one that only another module needs (without poe2_lang_mods the zip of 25 Dec 2026 wouldn't have started)
inside, todo = set(), ["poe2_roller"]
while todo:
    one = todo.pop()
    if one not in inside:
        inside.add(one)
        todo += re.findall(r"^\s*(?:import|from) (poe2_\w+)", open(os.path.join(ROOT, one + ".py"), encoding="utf-8").read(), re.M)
check(len(inside) > 30 and not {f"{x}.py" for x in inside} - set(mrz.FILES), ("missing in tools/make_release_zip.py", sorted({f"{x}.py" for x in inside} - set(mrz.FILES))))
tracked = subprocess.run(["git", "-C", ROOT, "ls-files"], capture_output=True, text=True).stdout.split()
need = ("Start_RollsOfExile.bat", "Start-RollsOfExile.ps1", "Start_RollsOfExile.command", "data/RollsOfExile.png",
        "RollsOfExile.ico", "poe2_luck.py")
if all(n in tracked for n in need):
    out = tempfile.mkdtemp()
    paths = mrz.main(out)
    names = sorted(os.path.basename(p) for p in paths)
    v = re.search(r'APP_VERSION = "([^"]+)"', src).group(1)
    check(names == sorted([f"RollsOfExile-{v}.zip", f"RollsOfExile-Safe-{v}.zip", f"PoE2Roller-{v}.zip",
                           f"PoE2Roller-Safe-{v}.zip"]), names)
    by = {os.path.basename(p): open(p, "rb").read() for p in paths}
    check(by[f"PoE2Roller-{v}.zip"] == by[f"RollsOfExile-{v}.zip"]
          and by[f"PoE2Roller-Safe-{v}.zip"] == by[f"RollsOfExile-Safe-{v}.zip"], "bridge copies are identical")
    check(OLD_ZIP_RE.match(f"PoE2Roller-{v}.zip") and OLD_SAFE_RE.match(f"PoE2Roller-Safe-{v}.zip")
          and not OLD_ZIP_RE.match(f"PoE2Roller-Safe-{v}.zip"), "the old updater finds its own edition's copy")
    for p in paths:
        sha = open(p + ".sha256").read().split()
        check(sha[1] == os.path.basename(p), sha)
    with zipfile.ZipFile(os.path.join(out, f"RollsOfExile-{v}.zip")) as z:
        zn = z.namelist()
        check(all(n.startswith("RollsOfExile/") for n in zn), zn[:3])
        check("RollsOfExile/Start_RollsOfExile.bat" in zn and "RollsOfExile/data/RollsOfExile.png" in zn, "contents")
        check(not any(n.endswith("Start_PoE2Roller.bat") for n in zn), "a new download has only the new launcher")
    with zipfile.ZipFile(os.path.join(out, f"RollsOfExile-Safe-{v}.zip")) as z:
        check(all(n.startswith("RollsOfExile-Safe/") for n in z.namelist()), "Safe top folder")
        for f in ("requirements.txt", "Start-RollsOfExile.ps1", "Start_RollsOfExile.command"):
            check("pyautogui" not in z.read("RollsOfExile-Safe/" + f).decode(), f"Safe {f}")
        check('EDITION = "safe"' in z.read("RollsOfExile-Safe/poe2_edition.py").decode(), "Safe edition file")
    # pictures go in whole, in both editions (a text conversion once broke them)
    for zp, top in ((f"RollsOfExile-{v}.zip", "RollsOfExile"), (f"RollsOfExile-Safe-{v}.zip", "RollsOfExile-Safe")):
        with zipfile.ZipFile(os.path.join(out, zp)) as z:
            for f in ("data/RollsOfExile.png", "data/RollsOfExile_64.png"):
                b = z.read(f"{top}/{f}")
                check(b[:8] == b"\x89PNG\r\n\x1a\n" and b == open(os.path.join(ROOT, f), "rb").read(), f"{zp}: {f}")
    files = UP.zip_files(os.path.join(out, f"RollsOfExile-{v}.zip"))
    check("Start_RollsOfExile.bat" in files and "data/RollsOfExile.png" in files, "an update writes the new files")
else:
    print("note: rename files not committed yet: release zips not checked")

# ---- the release workflow: new exe names with the icon, the old names copied, all of them published
wf = open(os.path.join(ROOT, ".github", "workflows", "build-exe.yml"), encoding="utf-8").read()
check("--name RollsOfExile" in wf and "--name RollsOfExile-Safe" in wf and "--icon RollsOfExile.ico" in wf, "build")
for n in ("RollsOfExile.exe", "RollsOfExile-Safe.exe", "PoE2Roller.exe", "PoE2Roller-Safe.exe",
          "RollsOfExile-${{ steps.ver.outputs.v }}.zip", "PoE2Roller-${{ steps.ver.outputs.v }}.zip",
          "RollsOfExile-Safe-${{ steps.ver.outputs.v }}.zip", "PoE2Roller-Safe-${{ steps.ver.outputs.v }}.zip"):
    check(f"dist/{n}\n" in wf and f"dist/{n}.sha256" in wf, f"published: {n}")
check("name: Rolls of Exile v" in wf, "release title")

# ---- the icon: shipped with the program, used for the window, drawn on Home (falls back when missing)
for n in ("data/RollsOfExile.png", "data/RollsOfExile_64.png", "RollsOfExile.ico"):
    check(os.path.exists(os.path.join(ROOT, n)), n)
check("iconphoto" in src and "RollsOfExile.png" in src, "window icon")
a = m.App()
a.clog.enabled = False
check(a._icon_path("RollsOfExile.png") and os.path.exists(a._icon_path("RollsOfExile.png")), "icon found")
with mock.patch.object(m.os.path, "exists", lambda p: False):
    check(a._icon_path("RollsOfExile.png") is None, "no icon file: no crash, the drawn logo is used")
print(ok, "checks passed")
