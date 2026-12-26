"""What differs on Linux and Mac (poe2_desktop.py): folders, fonts, mouse wheel, sounds, voice, update files. On a computer with Xvfb and
python-xlib also the real thing, on a screen of its own: a stand-in for the game copies an item, and the app hears and reads it.
Usage: python tests/smoke_desktop.py"""
import os, shutil, subprocess, sys, tempfile, threading, time, types
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]; sys.dont_write_bytecode = True
import poe2_desktop as DK
import poe2_alerts as AL
import poe2_clientlog as LG
import poe2_filter as FL
import poe2_update as UP
import poe2_trust as TU
import poe2_voice as VO
checks = 0
def check(ok, what):
    global checks
    checks += 1
    if not ok:
        print("FAILED:", what); sys.exit(1)
tmp = tempfile.mkdtemp()
def put(*parts, text="x"):
    p = os.path.join(*parts); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f: f.write(text)
    return p

# ---- a small window beside something: on the monitor it is on, not on the main one
whole = (0, 0, 1920, 1080)
if sys.platform != "win32": check(DK.monitor_at(5, 5, whole) == whole, "only Windows says more")
else: l, t, r, b = DK.monitor_at(5, 5, whole); check(r - l >= 640 and b - t >= 400 and l <= 5 < r, (l, t, r, b))
right, above = (1920, 0, 3840, 1040), (-800, -1440, 4320, 0)
check(DK.popup_at(2500, 300, 20, 300, 200, right) == (2512, 326), "under it")
check(DK.popup_at(3700, 300, 20, 300, 200, right) == (3532, 326), "at the edge of its own monitor, not of the main one")
check(DK.popup_at(2500, 900, 20, 300, 200, right) == (2512, 694) and DK.popup_at(-700, -100, 20, 300, 200, above) == (-688, -306), "no room under it: above it")
check(DK.popup_at(2500, 500, 20, 300, 700, right) == (2512, 332) and DK.popup_at(2500, 400, 20, 300, 1200, right)[1] == 8, "too high for both: as much of it as fits")
check(DK.beside(2500, 300, 300, 200, right) == (2524, 316) and DK.beside(3700, 300, 300, 200, right) == (3376, 316), "beside the mouse: right of it, left of it at the edge")
check(DK.beside(3700, 1030, 300, 200, right) == (3376, 832) and DK.beside(-790, -1430, 300, 200, above) == (-766, -1414) and DK.beside(-700, -10, 300, 200, above) == (-676, -208), "it stays on its monitor")

# ---- the app's own folder
home = os.path.join(tmp, "home")
check(DK.data_base("win32", {"APPDATA": "C:/a"}, home) == "C:/a", "Windows: %APPDATA%, as always")
check(DK.data_base("win32", {}, home) == home, "Windows without it: the home folder, as always")
check(DK.data_base("darwin", {}, home) == os.path.join(home, "Library", "Application Support"), "Mac, as always")
check(DK.data_base("linux", {}, home) == os.path.join(home, ".local", "share"), "Linux")
check(DK.data_base("linux", {"XDG_DATA_HOME": "/data/me"}, home) == "/data/me", "Linux, when the player moved it")
check(DK.data_base("linux", {"XDG_DATA_HOME": "not/absolute"}, home) == os.path.join(home, ".local", "share"), "a relative one doesn't count")

# ---- the game's files on Linux: Steam's own library, one on another drive, Steam from Flatpak
check(DK.game_logs("win32", home) == [] and DK.game_settings("win32", home) == [], "Windows keeps its own list")
check(DK.game_logs("linux", home) == [], "no Steam, no log")
steam, disk = os.path.join(home, ".local", "share", "Steam"), os.path.join(tmp, "disk2", "Games")
put(steam, "steamapps", "libraryfolders.vdf", text='"libraryfolders"\n{\n\t"0"\n\t{\n\t\t"path"\t\t"%s"\n\t}\n\t"1"\n\t{\n\t\t"path"\t\t"%s"\n\t\t"label"\t\t""\n\t}\n}\n' % (steam, disk))
os.makedirs(os.path.join(disk, "steamapps"))
log2 = put(disk, "steamapps", "common", "Path of Exile 2", "logs", "Client.txt")
check(DK.game_logs("linux", home) == [log2], ("the game on a second drive", DK.game_logs("linux", home)))
log1 = put(steam, "steamapps", "common", "Path of Exile 2", "logs", "Client.txt")
os.utime(log1, (time.time() - 9999,) * 2)
check(DK.game_logs("linux", home) == [log2, log1], "two of them: the one written last comes first")
if os.name != "nt":
    os.makedirs(os.path.join(home, ".steam")); os.symlink(steam, os.path.join(home, ".steam", "steam"))
    check(DK.game_logs("linux", home) == [log2, log1], "the same library by another name counts once")
cfg = os.path.join(disk, "steamapps", "compatdata", "2694490", "pfx", "drive_c", "users", "steamuser", "Documents", "My Games", "Path of Exile 2")
os.makedirs(cfg)
check(DK.game_settings("linux", home) == [cfg], ("the game's settings and filters", DK.game_settings("linux", home)))
flat = os.path.join(tmp, "flat")
log3 = put(flat, ".var", "app", "com.valvesoftware.Steam", ".local", "share", "Steam", "steamapps", "common", "Path of Exile 2", "logs", "Client.txt")
check(DK.game_logs("linux", flat) == [log3], "Steam from Flatpak")
# Windows: the launchers know where the game is, on any drive
entries = {(r"Software\Valve\Steam", "SteamPath"): steam}
check(set(DK.game_folders("win32", lambda *at: entries.get(at, ""))) == {os.path.join(x, "steamapps", "common", "Path of Exile 2") for x in (steam, disk)}, "Steam's list")
entries[(r"Software\DaumGames\POE2", "InstallPath")] = "D:\\Games\\Path of Exile2"; entries[(r"Software\Kakaogames\POE2", "InstallPath")] = "E:\\Kakaogames\\Path of Exile2"
check(DK.game_folders("win32", lambda *at: entries.get(at, ""))[:2] == ["E:\\Kakaogames\\Path of Exile2", "D:\\Games\\Path of Exile2"], "Kakao's launcher, now and before June 2026")
check(DK.game_folders("win32", lambda *at: "") == [] == DK.game_folders("linux") == DK.game_folders("darwin") and DK._registry("Software\\Nobody\\Has\\This", "x") == "", "no launcher")
mac = os.path.join(tmp, "mac")
put(mac, "Library", "Caches", "com.GGG.PathOfExile", "Logs", "Client.txt")
check(DK.game_logs("darwin", mac) == [], "Path of Exile 1's log isn't this game's")
log4 = put(mac, "Library", "Caches", "com.GGG.PathOfExile2", "Logs", "Client.txt")
check(DK.game_logs("darwin", mac) == [log4], ("Mac", DK.game_logs("darwin", mac)))
real = DK.game_logs
DK.game_logs = lambda *a: [log2]
check(LG.find_log("", folders=[]) == log2, "the app finds it")
check(LG.find_log(log1) == log1, "the player's own choice first")
DK.game_logs = real

# ---- mouse wheel: up is negative
E = lambda delta=0, num="??": types.SimpleNamespace(delta=delta, num=num)
check([DK.wheel_steps(E(d), "win32") for d in (120, -120, 240, 60)] == [-1, 1, -2, 0], "Windows: exactly as before")
check([DK.wheel_steps(E(num=n), "linux") for n in (4, 5)] == [-1, 1], "Linux: the wheel is two buttons")
check([DK.wheel_steps(E(d), "linux") for d in (120, -120)] == [-1, 1], "Linux with Tk 9")
check([DK.wheel_steps(E(d), "darwin") for d in (1, -1, -3, 120, -240)] == [-1, 1, 3, -1, 2], "Mac: small numbers, and Windows' with Tk 9")
check(DK.wheel_events("win32") == ("<MouseWheel>",) and DK.wheel_events("linux") == ("<MouseWheel>", "<Button-4>", "<Button-5>"), "what to listen to")

# ---- fonts: the letters the window was made with, or the system's if they aren't there
fonts = os.path.join(ROOT, "fonts")
files = sorted(f for f in os.listdir(fonts) if f.endswith(".ttf"))
check(files == ["DejaVuSans.ttf", "DejaVuSansMono.ttf", "selawk.ttf", "selawkb.ttf", "selawksb.ttf"], files)
check(all(os.path.exists(os.path.join(fonts, n)) for n in ("LICENSE-Selawik.txt", "LICENSE-DejaVu.txt")), "with their licences")
conf = DK.fonts_conf(fonts, "/tmp/c & d", "/etc/fonts/fonts.conf")
import xml.etree.ElementTree as ET
tree = ET.fromstring(conf[conf.index("<fontconfig>"):])
kinds = [e.tag for e in tree]
check(kinds.index("match") < kinds.index("include"), "our names come before the system's rules, or those win")
check(tree.find("dir").text == fonts and tree.find("cachedir").text == "/tmp/c & d", "folders")
pairs = {m.find("test/string").text: m.find("edit/string").text for m in tree.findall("match")}
check(pairs == {"Segoe UI": "Selawik", "Segoe UI Semibold": "Selawik Semibold", "Segoe UI Symbol": "DejaVu Sans", "Consolas": "DejaVu Sans Mono"}, pairs)
check(tree.find("selectfont/rejectfont/pattern/patelt").get("name") == "color", "no colour emoji: older Tk versions crash on them")
# every sign the window draws is in the font that draws it on Linux
try:
    from fontTools.ttLib import TTFont
    have = set(TTFont(os.path.join(fonts, "DejaVuSans.ttf")).getBestCmap()) | set(TTFont(os.path.join(fonts, "selawk.ttf")).getBestCmap())
    src = "".join(open(os.path.join(ROOT, f), encoding="utf-8").read() for f in os.listdir(ROOT) if f.startswith("poe2_") and f.endswith(".py") and f != "poe2_lang.py")
    odd = {c for c in src if 0x2000 < ord(c) and not 0x3000 <= ord(c) <= 0x9fff and not 0xac00 <= ord(c) <= 0xd7ff}
    check(not {c for c in odd if ord(DK.sign(c, "linux")) not in have}, ("signs without a picture", {c for c in odd if ord(DK.sign(c, "linux")) not in have}))
except ImportError:
    pass
check(DK.mac_font(("Segoe UI", 9, "bold")) == ("Selawik", 12, "bold") and DK.mac_font(("Segoe UI Symbol", -20)) == ("Apple Symbols", -20), "Mac: name and size")
check(DK.mac_font("TkDefaultFont") == "TkDefaultFont" and DK.mac_font(("Arial", 12)) == ("Arial", 16), "others")
check(DK.sign("⌖", "win32") == "⌖" and DK.sign("⌖", "darwin") == "⌖" and DK.sign("✕", "linux") == "✕", "only on Linux, only the ones that are missing")

# ---- programs the app starts get the computer's own surroundings, not the ones of the packed app
env = {"LD_LIBRARY_PATH": "/tmp/_MEI1", "LD_LIBRARY_PATH_ORIG": "/opt/x", "PATH": "/bin"}
DK.clean_env(env); check(env == {"LD_LIBRARY_PATH": "/opt/x", "PATH": "/bin"}, env)
env = {"LD_LIBRARY_PATH": "/tmp/_MEI1", "PATH": "/bin"}
DK.clean_env(env, packed=True); check(env == {"PATH": "/bin"}, env)
env = {"LD_LIBRARY_PATH": "/opt/mine", "PATH": "/bin"}
DK.clean_env(env, packed=False); check(env == {"LD_LIBRARY_PATH": "/opt/mine", "PATH": "/bin"}, "not packed: the player's own setting stays")

# ---- the certificates every website is checked with: a packed app only knows where the computer it was made on keeps them
P = lambda cafile=None, capath=None: types.SimpleNamespace(cafile=cafile, capath=capath)
there = lambda *names: lambda p: p in names
FEDORA, MAC_ = "/etc/pki/tls/certs/ca-bundle.crt", "/etc/ssl/cert.pem"
for name, paths, exists, want in (("found by itself", P("/usr/lib/ssl/cert.pem"), there(FEDORA), None), ("a folder that is there", P(None, "/usr/lib/ssl/certs"), there("/usr/lib/ssl/certs"), None),
                                  ("Fedora", P(), there(FEDORA), FEDORA), ("Mac", P(), there(MAC_), MAC_), ("nothing anywhere", P(), there(), None)):
    env = {}; DK.use_certificates(env, paths, exists); check(env.get("SSL_CERT_FILE") == want, (name, env))
env = {"SSL_CERT_FILE": "/my/own.pem"}; DK.use_certificates(env, P(), there(FEDORA)); check(env == {"SSL_CERT_FILE": "/my/own.pem"}, "the player's own choice stays")

# ---- words
check([DK.words(p)["note"] for p in ("win32", "linux", "darwin")] == ["Windows notification", "Desktop notification", "Mac notification"], "names")
check([DK.words(p)["start"] for p in ("win32", "linux", "darwin")] == ["Start_RollsOfExile.bat", "Start_RollsOfExile.sh", "Start_RollsOfExile.command"], "launchers")

# ---- voice and alerts on Linux: what is started, with what
ran = []
def runner(there, fail=()):
    def run(cmd, **k):
        ran.append(cmd)
        return types.SimpleNamespace(returncode=1 if cmd[0] in fail else 0, stdout="", stderr="", poll=lambda: None, terminate=lambda: ran.append(["stopped", cmd[0]]))
    return run, lambda n: "/usr/bin/" + n if n in there else None
run, which = runner(("spd-say", "espeak-ng"))
s = VO._LinuxSpeech(run, run, which)
s("Next: Regal Orb.", 100)
check(ran[-1][0] == "spd-say" and ran[-1][-2:] == ["--", "Next: Regal Orb."] and "100" in ran[-1] and "en" in ran[-1], ran)
s("-x", 50); check(ran[-1][-2:] == ["--", "-x"] and "0" in ran[-1], ("half volume", ran[-1]))
ran.clear(); run, which = runner(("spd-say", "espeak-ng"), fail=("spd-say",))
s = VO._LinuxSpeech(run, run, which); s("No.", 100)
check(ran[-1][0] == "espeak-ng" and ran[-1][-1] == "No.", ("the first one doesn't work: the next one", ran))
s("Got it.", 100); check(["stopped", "espeak-ng"] in ran and ran[-1][-1] == "Got it.", ("the newest sentence cuts off the one before", ran))
run, which = runner(())
try:
    VO._LinuxSpeech(run, run, which)("No.", 100); check(False, "must say that there is no voice")
except OSError as e:
    check("speech-dispatcher" in str(e) and "espeak-ng" in str(e), str(e))
ran.clear(); run, which = runner(("notify-send", "paplay"))
check(AL.linux_note("a <b>", "c", run, which) == "" and ran[-1][0] == "notify-send" and ran[-1][-2:] == ["a <b>", "c"], ran)
check("&lt;" in (AL.linux_note("a", "c <d>", run, which) or ran[-1][-1]), "the text can hold < and >")
check("notify-send" in AL.linux_note("a", "b", *runner(())), "says what is missing")
for event in ("hit", "end"):
    ran.clear(); check(AL.linux_sound(event, *runner(("paplay",))) == "" and ran[-1][0] == "paplay", ran)
    import wave
    with wave.open(ran[-1][-1]) as w:
        check(0.1 < w.getnframes() / w.getframerate() < 1.5, "a short sound")
ran.clear(); AL.linux_sound("hit", *runner(("aplay",))); check(ran[-1][0] == "aplay", ran)
check("sound" in AL.linux_sound("hit", *runner(())).lower(), "no player: says so")

# ---- updates: each system only ever gets its own file
# Windows' downloads and the ones for Linux and Mac are two projects on GitHub, so nobody can take the wrong file (owner, 23 Dec 2026)
asked_for = []
def release(there):
    import io, json, urllib.error
    def answer(url, timeout=12):
        asked_for.append(url)
        repo = url.split("/repos/")[1].split("/releases")[0]
        if repo not in there: raise urllib.error.HTTPError(url, 404, "no", None, None)
        return io.BytesIO(json.dumps({"tag_name": "v9.9.9", "html_url": f"https://github.com/{repo}/releases/tag/v9.9.9",
                                      "assets": [{"name": n, "browser_download_url": repo + "/" + n} for n in there[repo]]}).encode())
    UP._get = answer
get = UP._get
OURS, THEIRS = "Tooshort14/RollsOfExile", "Tooshort14/RollsOfExile-Linux-Mac"
W = ["RollsOfExile.exe", "RollsOfExile-Safe.exe", "RollsOfExile-9.9.9.zip", "RollsOfExile-Safe-9.9.9.zip"]
X_, M_ = "RollsOfExile-Safe-Linux", "RollsOfExile-Safe-Mac.zip"
release({OURS: W, THEIRS: [X_, X_ + ".sha256", M_, M_ + ".sha256"]})
got = {(p, e): UP.fetch_latest_release(edition=e, platform=p, packed=True) for p in ("win32", "linux", "darwin") for e in ("safe", "full")}
check(got["win32", "safe"]["exe_url"] == OURS + "/RollsOfExile-Safe.exe" and got["win32", "full"]["exe_url"] == OURS + "/RollsOfExile.exe", "Windows: as before")
check(got["linux", "safe"]["exe_url"] == f"{THEIRS}/{X_}" and got["linux", "safe"]["exe_sha"] == f"{THEIRS}/{X_}.sha256" and THEIRS in got["linux", "safe"]["page"], got["linux", "safe"])
check(got["darwin", "safe"]["exe_url"] == f"{THEIRS}/{M_}", got["darwin", "safe"])
for p, mine, other in (("win32", OURS, THEIRS), ("linux", THEIRS, OURS), ("darwin", THEIRS, OURS)):
    asked_for.clear(); UP.fetch_latest_release(edition="safe", platform=p, packed=True)
    check(asked_for and all(f"/{mine}/releases" in u for u in asked_for), (p, "only ever asks its own project", asked_for))
check(got["linux", "full"]["exe_url"] is None and got["darwin", "full"]["exe_url"] is None, "there is no Full version for them: never the Safe one, never an .exe")
check(all(got["linux", e]["zip_url"] is None for e in ("safe", "full")), "no Windows zip for a packed Linux app")
g = UP.fetch_latest_release(edition="safe", platform="darwin", packed=False); check(g["zip_url"] == OURS + "/RollsOfExile-Safe-9.9.9.zip", ("the script version on a Mac: as before", g))
release({OURS: W}); asked_for.clear()
check(UP.fetch_latest_release(edition="safe", platform="linux", packed=True) is None and not any(f"/{OURS}/" in u for u in asked_for), "nothing there yet: none, and no look at Windows' files")
release({OURS: W + [X_, M_]})                       # even if someone put them there by mistake
g = UP.fetch_latest_release(edition="safe", platform="win32", packed=True); check(g["exe_url"].endswith(".exe") and g["zip_url"].endswith("-Safe-9.9.9.zip"), g)
# what Windows players download has nothing for Linux in it, and the two release recipes can't run in each other's project
import make_release_zip as MR
check(not [f for f in MR.FILES if f.endswith(".sh") or "linux" in f.lower()] and '"fonts/' not in open(MR.__file__, encoding="utf-8").read(), "Windows' zips")
flow = lambda n_: open(os.path.join(ROOT, ".github", "workflows", n_), encoding="utf-8").read()
check(f"if: github.repository == '{THEIRS}'" in flow("linux-mac-release.yml"), "their recipe never runs in Windows' project")
if os.path.exists(os.path.join(ROOT, ".github", "workflows", "build-exe.yml")):          # in the main project
    check(f"if: github.repository == '{OURS}'" in flow("build-exe.yml") and not any(w_ in flow("build-exe.yml") for w_ in ("Safe-Linux", "Safe-Mac")), "Windows' recipe")
    check("gh release" not in flow("linux-mac-test.yml") and "action-gh-release" not in flow("linux-mac-test.yml"), "the test recipe publishes nothing")
    if shutil.which("git") and os.path.isdir(os.path.join(ROOT, ".git")):
        x = os.path.join(tmp, "export")
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "export_linux_mac.py"), "0.20.1.7", x], check=True, stdout=subprocess.DEVNULL)
        names = [os.path.relpath(os.path.join(d_, f), x).replace(os.sep, "/") for d_, _s, fs in os.walk(x) for f in fs]
        check(not [n_ for n_ in names if n_.endswith((".bat", ".ps1", ".ico", ".exe")) or n_.startswith("claude")] and [n_ for n_ in names if n_.startswith(".github")] == [".github/workflows/linux-mac-release.yml"], names)
        code_ = {n_: open(os.path.join(x, n_), encoding="utf-8").read() for n_ in ("poe2_roller.py", "poe2_edition.py", "Start_RollsOfExile.sh", "Start_RollsOfExile.command", "README.md")}
        check('APP_VERSION = "0.20.1.7"' in code_["poe2_roller.py"] and 'EDITION = "safe"' in code_["poe2_edition.py"] and "environ" not in code_["poe2_edition.py"], "version and edition")
        check("pyautogui" not in code_["Start_RollsOfExile.sh"] + code_["Start_RollsOfExile.command"] and "only for Linux and Mac" in code_["README.md"], "launchers and front page")
        check(UP.is_newer("0.20.1.2", "0.20.1.1") and UP.is_newer("0.20.2", "0.20.1.9") and not UP.is_newer("0.20.1", "0.20.1.1"), "a tester's copy finds the next one")
UP._get = get
if os.name != "nt":
    d = os.path.join(tmp, "upd"); old = put(d, "RollsOfExile-Safe-Linux", text="old"); new = put(d, "new", text="new")
    started = []
    UP.swap_file(new, old, start=lambda cmd, **k: started.append((cmd, k)))
    check(open(old).read() == "new" and os.access(old, os.X_OK) and not os.path.exists(new), "the new file is in its place and can be started")
    check(started[0][0] == [old] and started[0][1]["start_new_session"] and not [k for k in started[0][1]["env"] if k.startswith(("_PYI", "_MEI"))], started)
    # Mac: a stand-in for its unpacking program
    apps = os.path.join(tmp, "Applications"); app = os.path.join(apps, "Rolls.app"); put(app, "Contents", "v", text="old")
    def ditto(good):
        def run(cmd, **k):
            if good: put(cmd[-1], "Rolls.app", "Contents", "v", text="new")
        return run
    for good in (False, True):
        started.clear()
        try:
            UP.swap_app("x.zip", app, start=lambda cmd, **k: started.append(cmd), run=ditto(good)); failed = False
        except RuntimeError:
            failed = True
        check(failed != good and open(os.path.join(app, "Contents", "v")).read() == ("new" if good else "old") and bool(started) == good, ("a download without an app changes nothing", good))
    check(started[0][-1] == app and len(os.listdir(apps)) == 2, ("the old one is kept until the app has closed", os.listdir(apps)))
    real_rename, left = os.rename, [2]
    def rename(a, b):
        left[0] -= 1
        if left[0] == 0: raise OSError("no room")
        real_rename(a, b)
    os.rename = rename
    try:
        UP.swap_app("x.zip", app, start=lambda *a, **k: check(False, "must not start"), run=ditto(True))
    except OSError:
        pass
    os.rename = real_rename
    check(open(os.path.join(app, "Contents", "v")).read() == "new", "when the swap fails the app is still there")
    check(UP.can_replace(app) and not UP.can_replace("/private/var/folders/x/AppTranslocation/1/d/Rolls.app") and not UP.can_replace(os.path.join(tmp, "none", "x")), "where it can't")
check(DK.own_file("/home/me/R", "linux") == "/home/me/R" and DK.own_file("C:/a.exe", "win32") == "C:/a.exe", "the file the player downloaded")
check(DK.own_file("/Applications/Rolls of Exile Safe.app/Contents/MacOS/x", "darwin") == "/Applications/Rolls of Exile Safe.app", "Mac: the whole app")

# ---- "Is this the real one?": compares the program itself
import hashlib, io
f_ = put(tmp, "R", text="the real one"); sha = hashlib.sha256(b"the real one").hexdigest()
asked = []
def answer(url, timeout=12):
    asked.append(url); return io.BytesIO(f"{sha}  x\n".encode())
check(TU.check_exe(f_, "9.9.9", "safe", answer, "linux")[0] == "real" and asked[-1].endswith(f"/{THEIRS}/releases/download/v9.9.9/{X_}.sha256"), asked)
check(TU.check_exe(put(tmp, "S", text="another"), "9.9.9", "safe", answer, "linux")[0] == "changed", "a changed file is found")
check(TU.check_exe(f_, "9.9.9", "safe", answer, "win32")[0] == "real" and asked[-1].endswith(f"/{OURS}/releases/download/v9.9.9/RollsOfExile-Safe.exe.sha256"), "Windows: as before")
check("virus scan" in TU.doubt("win32") and not any("virus" in TU.doubt(p, True) for p in ("linux", "darwin")) and all("SHA-256" in TU.doubt(p, True) for p in ("linux", "darwin")), "only Windows' files get a virus scan: the others don't claim one")
check(TU.check_exe(mac, "9.9.9", "safe", answer, "darwin")[0] == "unknown", "Mac: an app is a folder, says that it can't")

# ---- the real thing, on a screen of its own
def on_a_screen():
    if not sys.platform.startswith("linux") or not shutil.which("Xvfb"):
        return "no Xvfb"
    try:
        from Xlib import X, XK, display
        from Xlib.ext import xtest
        from Xlib.protocol import event
    except ImportError:
        return "no python-xlib"
    r, w = os.pipe()
    xv = subprocess.Popen(["Xvfb", "-displayfd", str(w), "-screen", "0", "800x600x24", "-nolisten", "tcp"], pass_fds=[w], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.close(w); no = b""
    while not no.endswith(b"\n"):
        b = os.read(r, 1)
        if not b: return "Xvfb didn't start"
        no += b
    os.environ["DISPLAY"] = ":" + no.decode().strip()
    os.environ.pop("XAUTHORITY", None)
    try:
        d = display.Display(); root = d.screen().root
        at = d.intern_atom; CB, UTF = at("CLIPBOARD"), at("UTF8_STRING")
        # the desktop's text size
        check(DK.text_dpi() is None, "it says nothing")
        for text, want in ((b"Xcursor.size:\t24\nXft.dpi:\t144\nXft.antialias:\t1\n", 144), (b"*color: x\n", None)):
            root.change_property(at("RESOURCE_MANAGER"), at("STRING"), 8, text); d.sync()
            check(DK.text_dpi() == want, (text, DK.text_dpi()))
        # nothing on the clipboard, no window in front
        check(DK.clip_get() == "" and not DK.game_in_front(), "an empty screen")
        # the app copies, others read it: another program, the app itself, more than once
        check(DK.clip_set("Chaos ×2 → ok\nsecond") and DK.clip_get() == "Chaos ×2 → ok\nsecond", ("own text", DK.clip_get()))
        if shutil.which("xclip"):
            out = lambda *a: subprocess.run(["xclip", "-selection", "clipboard", *a], capture_output=True, timeout=5).stdout.decode()
            check(out("-o") == "Chaos ×2 → ok\nsecond", "another program reads it")
            check("UTF8_STRING" in out("-o", "-t", "TARGETS"), "and can ask what there is")
            big = "0123456789äö→" * 60000
            check(DK.clip_set(big) and out("-o") == big, "a long text for another program")
            subprocess.run(["xclip", "-selection", "clipboard", "-i"], input=(big + "x").encode(), timeout=5, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            check(any(DK.clip_get() == big + "x" for _ in range(4)), "a long text from another program (sent in parts)")      # it gives up after a while: a busy machine needs a second try
        # another program that never answers: gives up
        dead = root.create_window(0, 0, 1, 1, 0, X.CopyFromParent); dead.set_selection_owner(CB, X.CurrentTime); d.sync()
        t = time.time(); check(DK.clip_get(0.4) == "" and time.time() - t < 1.5, "no answer: gives up")
        # the stand-in for the game: takes the clipboard with a new window for each copy, the way Wine does
        game = root.create_window(10, 10, 300, 200, 0, X.CopyFromParent, event_mask=X.KeyPressMask)
        game.set_wm_name("Path of Exile 2"); game.set_wm_class("steam_app_2694490", "steam_app_2694490"); game.map(); d.sync()
        items = {"text": "", "left": False}
        def serve():
            g = display.Display(); own = None
            while not items["left"]:
                if items["text"]:
                    text, items["text"] = items["text"], ""
                    own = g.screen().root.create_window(0, 0, 1, 1, 0, X.CopyFromParent); own.set_selection_owner(CB, X.CurrentTime); g.sync()
                    items["now"] = text
                while g.pending_events():
                    e = g.next_event()
                    if e.type == X.SelectionRequest:
                        if e.target == g.intern_atom("UTF8_STRING"):
                            e.requestor.change_property(e.property, e.target, 8, items["now"].encode())
                            p = e.property
                        else:
                            p = X.NONE
                        e.requestor.send_event(event.SelectionNotify(time=e.time, requestor=e.requestor, selection=e.selection, target=e.target, property=p)); g.flush()
                time.sleep(0.003)
        threading.Thread(target=serve, daemon=True).start()
        n = DK.clip_count(); check(DK.clip_count() == n, "nothing copied, nothing counted")
        items["text"] = "one"; time.sleep(0.15)
        check(DK.clip_count() > n and DK.clip_get() == "one", ("a copy counts", DK.clip_count(), n))
        n = DK.clip_count(); items["text"] = "one"; time.sleep(0.15); check(DK.clip_count() > n, "the same text again counts, too")
        n = DK.clip_count(); DK.clip_get(); check(DK.clip_count() == n, "reading isn't a change")
        # which window is in front: by the desktop's word, or by the keyboard focus without one
        game.set_input_focus(X.RevertToParent, X.CurrentTime); d.sync()
        check(DK.game_in_front(), "in front: by the keyboard focus")
        other = root.create_window(0, 0, 50, 50, 0, X.CopyFromParent); other.set_wm_name("Path of Exile 2 trade - Browser"); other.map(); d.sync()
        for win, yes in ((game, True), (other, False)):
            root.change_property(at("_NET_ACTIVE_WINDOW"), at("WINDOW"), 32, [win.id]); d.sync()
            check(DK.game_in_front() == yes, ("in front: by the desktop's word", yes))
        root.change_property(at("_NET_ACTIVE_WINDOW"), at("WINDOW"), 32, [game.id]); d.sync()
        # keys, by what they are on this keyboard
        code = lambda n_: d.keysym_to_keycode(XK.string_to_keysym(n_))
        def key(name, down):
            xtest.fake_input(d, X.KeyPress if down else X.KeyRelease, name if isinstance(name, int) else code(name)); d.sync()
        held = lambda: [DK.key_down(v) for v in (0x11, 0x12, 0x43)]
        check(held() == [False] * 3, held())
        key("Control_L", 1); key("Alt_L", 1); check(held() == [True, True, False], held())
        c = code("c"); key(c, 1); check(held() == [True] * 3, held())
        for k in (c, "Alt_L", "Control_L"): key(k, 0)
        check(held() == [False] * 3, held())
        listen(d, key, c, items, game, other, at)
        if shutil.which("setxkbmap") and subprocess.run(["setxkbmap", "ru"], capture_output=True).returncode == 0:
            time.sleep(0.2); DK.forget()
            key(c, 1); check(DK.key_down(0x43), "a Russian keyboard: the same key"); key(c, 0)
        items["left"] = True; time.sleep(0.05)
        d.close()
        return ""
    finally:
        DK.forget(); xv.terminate(); xv.wait(5)

def listen(d, key, c, items, game, other, at):
    """The Safe edition's live helper hears the player's Ctrl+Alt+C and reads the item once."""
    from Xlib import X
    import poe2_ears as EA
    got, reads, open_ = [], [], [True]
    real_get = DK.clip_get
    def read():
        reads.append(1); return real_get()
    ears = EA.Ears(lambda: open_[0], read, got.append)
    ears.start()
    def press(text, hold=0.08, mods=("Control_L", "Alt_L"), late=0.03):
        got.clear(); reads.clear()
        for m in mods: key(m, 1)
        key(c, 1); time.sleep(late)
        if text: items["text"] = text
        time.sleep(hold); key(c, 0)
        for m in mods[::-1]: key(m, 0)
        time.sleep(0.35)
        return list(got), len(reads)
    time.sleep(0.15)
    check(press("item 1") == (["item 1"], 1), ("one press, one read", got, reads))
    check(press("item 1") == (["item 1"], 1), "the same item again")
    for i in range(8):
        check(press(f"fast {i}", hold=0.045, late=0) == ([f"fast {i}"], 1), ("a quick press, and a game that copies at once", i, got))
    check(press("held", hold=0.8) == (["held"], 1), "held down is one press")
    check(press("") == ([], 0), "nothing under the mouse: nothing is read")
    time.sleep(EA.Ears.WAIT)                                     # it still waits for that press's copy
    check(press("plain", mods=("Control_L",)) == ([], 0), "Ctrl+C alone isn't it")
    check(press("alt", mods=("Alt_L",)) == ([], 0), "Alt+C alone isn't it")
    open_[0] = False; time.sleep(0.1); check(press("closed") == ([], 0), "only with the live helper open"); open_[0] = True; time.sleep(0.1)
    root = d.screen().root
    root.change_property(at("_NET_ACTIVE_WINDOW"), at("WINDOW"), 32, [other.id]); d.sync()
    check(press("elsewhere") == ([], 0), "only while the game is in front")
    root.change_property(at("_NET_ACTIVE_WINDOW"), at("WINDOW"), 32, [game.id]); d.sync()
    items["text"] = "copied by something else"; time.sleep(0.3)
    check(got == [] and reads == [], "a change without the player's keys isn't read")
    check(press("item 2") == (["item 2"], 1), "and it goes on")
    ears.stop()

left_out = on_a_screen()
shutil.rmtree(tmp, ignore_errors=True)
print(f"smoke_desktop: {checks} checks OK" + (f" (without a real screen: {left_out})" if left_out else ""))
