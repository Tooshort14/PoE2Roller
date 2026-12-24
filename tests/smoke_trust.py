# "Is it safe?" page (both editions): the list of websites is the whole truth, every request is noted, the download check tells a
# real copy from a changed one, Safe shows 0 clicks, Full says that it clicks and shows no count. Run: python tests/smoke_trust.py [safe]
import os, sys, re, glob, hashlib, io, json, tempfile, zipfile, subprocess, urllib.error, urllib.request
SAFE_RUN = "safe" in sys.argv[1:]
if SAFE_RUN:
    os.environ["POE2ROLLER_EDITION"] = "safe"
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
import poe2_trust as TU
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1

# ---- every web address in the program is on the page's list, or only opened in the player's browser
hosts = {}
for f in sorted(glob.glob(os.path.join(ROOT, "poe2_*.py"))):
    if f.endswith("poe2_trust.py"):
        continue
    text = open(f, encoding="utf-8").read()
    for h in re.findall(r"https?://([A-Za-z0-9.-]+\.[a-z]{2,})", text):
        hosts.setdefault(h.lower(), os.path.basename(f))
import poe2_lang as LN
for h in LN.HOSTS.values():
    hosts.setdefault(h, "poe2_lang.py")
check(len(hosts) >= 8, hosts)
for h, f in hosts.items():
    check(TU.site_of(h) or h in TU.BROWSER_ONLY, (h, f, "contacts a website the page doesn't list"))
for h in ("evil.com", "notpathofexile.com", "pathofexile.com.evil.com", "xpoe.ninja", "discord.com.evil.io"):
    check(TU.site_of(h) is None, (h, "isn't one of ours"))
for h in ("www.pathofexile.com", "fr.pathofexile.com", "web.poecdn.com", "poe.ninja", "api.github.com", "release-assets.githubusercontent.com",
          "objects.githubusercontent.com", "pobb.in", "discord.com", "canary.discord.com"):
    check(TU.site_of(h), h)
check(all(s.why and s.sent for s in TU.SITES), "each says why, and what it's told")

# ---- requests are noted as they go out, also the ones a site sends on
TU.watch()
seen = TU.contacted
seen.clear()
class Fake(urllib.request.BaseHandler):
    handler_order = 100
    def https_open(self, req):
        import email.message
        r = urllib.request.addinfourl(io.BytesIO(b"{}"), email.message.Message(), req.full_url, 200); r.msg = "OK"
        return r
urllib.request._opener.add_handler(Fake())
urllib.request.urlopen("https://poe.ninja/poe2/api/economy/leagues")
urllib.request.urlopen(urllib.request.Request("https://poe.ninja/x", headers={"User-Agent": "t"}), timeout=5)
urllib.request.urlopen("https://somewhere-else.com/x")
check(seen == {"poe.ninja": 2, "somewhere-else.com": 1}, seen)
rows = TU.site_rows()
by = {r["name"]: r for r in rows}
check(by["poe.ninja"]["asked"] == 2 and by["GitHub"]["asked"] == 0, by)
check([r["name"] for r in rows if r["unknown"]] == ["somewhere-else.com"], ("a site that isn't on the list stands out", rows))
TU.watch(); urllib.request.urlopen("https://poe.ninja/y") if False else None
seen.clear()

# ---- is this the real download?
class Resp(io.BytesIO):
    def __init__(s, b): super().__init__(b); s.headers = {"Content-Length": str(len(b))}
    def __enter__(s): return s
    def __exit__(s, *a): pass
def web(files):
    asked = []
    def get(url, timeout=12):
        asked.append(url)
        name = url.rsplit("/", 1)[-1]
        if name not in files:
            raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)
        return Resp(files[name])
    get.asked = asked
    return get
d = tempfile.mkdtemp()
exe = os.path.join(d, "whatever name.exe"); open(exe, "wb").write(b"MZ real" * 500)
sha = hashlib.sha256(open(exe, "rb").read()).hexdigest()
g = web({"RollsOfExile.exe.sha256": f"{sha}  RollsOfExile.exe\n".encode()})
st, text = TU.check_exe(exe, "0.19.0", "full", g, platform="win32")
check(st == "real" and "0.19.0" in text, (st, text))
check(g.asked == ["https://github.com/Tooshort14/RollsOfExile/releases/download/v0.19.0/RollsOfExile.exe.sha256"], g.asked)
g = web({"RollsOfExile-Safe.exe.sha256": b"0" * 64})
st, text = TU.check_exe(exe, "0.19.0", "safe", g, platform="win32")
check(st == "changed" and "github.com/Tooshort14/RollsOfExile" in text, (st, text))
st, text = TU.check_exe(exe, "9.9.9", "full", web({}), platform="win32")
check(st == "unknown" and "9.9.9" in text, ("a version GitHub doesn't have", st, text))
st, text = TU.check_exe(exe, "0.19.0", "full", web({"RollsOfExile.exe.sha256": b"<html>"}), platform="win32")
check(st == "unknown", ("an answer that isn't a checksum proves nothing", st, text))
def down(url, timeout=12): raise OSError("no internet")
st, text = TU.check_exe(exe, "0.19.0", "full", down, platform="win32")
check(st == "unknown" and "no internet" in text, (st, text))
# the script version: each file against the release's zip
folder = os.path.join(d, "RollsOfExile"); os.makedirs(os.path.join(folder, "data"))
files = {"poe2_roller.py": b"a = 1\r\n" * 300, "poe2_tools.py": b"b = 2\n", "data/x.json": b"{}", "README.md": b"hello"}
z = io.BytesIO()
with zipfile.ZipFile(z, "w") as zz:
    for n, b in files.items():
        zz.writestr("RollsOfExile/" + n, b)
zb = z.getvalue()
zsha = hashlib.sha256(zb).hexdigest().encode()
def put(**change):
    for n, b in files.items():
        open(os.path.join(folder, n), "wb").write(change.get(n.split(".")[0].split("/")[-1], b))
rel = {"RollsOfExile-0.19.0.zip": zb, "RollsOfExile-0.19.0.zip.sha256": zsha}
put(); st, text = TU.check_folder(folder, "0.19.0", "full", web(rel))
check(st == "real" and "4 files" in text, (st, text))
put(poe2_roller=b"a = 1\n" * 300); st, text = TU.check_folder(folder, "0.19.0", "full", web(rel))
check(st == "real", ("only the line ends differ", st, text))
put(poe2_tools=b"b = 3\n"); st, text = TU.check_folder(folder, "0.19.0", "full", web(rel))
check(st == "changed" and "poe2_tools.py" in text and "poe2_roller.py" not in text, (st, text))
put(); os.remove(os.path.join(folder, "poe2_tools.py")); st, text = TU.check_folder(folder, "0.19.0", "full", web(rel))
check(st == "changed" and "poe2_tools.py" in text, ("a missing file", st, text))
put(); open(os.path.join(folder, "poe2_extra.py"), "wb").write(b"import os\n"); st, text = TU.check_folder(folder, "0.19.0", "full", web(rel))
check(st == "changed" and "poe2_extra.py" in text, ("a program file the release doesn't have", st, text))
os.remove(os.path.join(folder, "poe2_extra.py")); open(os.path.join(folder, "poe2_roller_config.json"), "w").write("{}")
check(TU.check_folder(folder, "0.19.0", "full", web(rel))[0] == "real", "the player's own settings don't count")
rel["RollsOfExile-0.19.0.zip.sha256"] = b"1" * 64
check(TU.check_folder(folder, "0.19.0", "full", web(rel))[0] == "unknown", "a zip that doesn't fit its checksum proves nothing")
check(TU.check_folder(folder, "9.9.9", "full", web({}))[0] == "unknown", "no such version")

# ---- the words
facts = TU.facts(SAFE_RUN)
text = " ".join(t for _good, t in facts)
if SAFE_RUN:
    check("0 clicks" in text and "0 keys" in text and all(g for g, _t in facts), facts)
else:
    check("clicks" in facts[0][1] and facts[0][0] is False and "own risk" in facts[0][1], ("Full says it first", facts[0]))
    check(not re.search(r"\b\d[\d,]* (clicks|keys)", text), ("Full shows no count", text))
check("memory" in text and "password" in text, text)

# ---- the page
a = m.App()
a.clog.enabled = False
pages = {p["text"]: p for p in a.tabs._pages}
check("Is it safe?" in pages and not pages["Is it safe?"]["hidden"], sorted(pages))
class SyncThread:
    def __init__(s, target=None, args=(), daemon=None): s.t, s.a = target, args
    def start(s): s.t(*s.a)
m.threading.Thread = SyncThread
note = {}
a.tu_note = type("L", (), {"config": lambda s, **k: note.update(k)})()
with mock.patch.object(TU, "check_folder", lambda *x: ("changed", "2 files differ")):
    a._tu_check(); a._poll()
check(note.get("text") == "2 files differ" and note.get("fg") == m.RED, note)
with mock.patch.object(TU, "check_folder", lambda *x: ("real", "This is the real one")):
    a._tu_check(); a._poll()
check(note.get("fg") == m.GREEN, note)
got = {}
a._clip_put = lambda t: got.__setitem__("t", t)
a._tu_copy()
check("poe.ninja" in got["t"] and m.APP_VERSION in got["t"] and m.GGG_NOTICE in got["t"], got["t"])
check(("0 clicks" in got["t"]) == SAFE_RUN, got["t"][:200])
check(a.vars["alert_discord"].get() == "" or a.vars["alert_discord"].get() not in got["t"], "no webhook in the copy")
print(ok, "checks passed", "(Safe)" if SAFE_RUN else "(Full)")
if not SAFE_RUN:                                                 # and once more as the Safe edition
    raise SystemExit(subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_trust.py"), "safe"]).returncode)
