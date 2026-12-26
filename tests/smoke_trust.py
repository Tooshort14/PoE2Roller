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
check(len(hosts) >= 8, hosts)
for h, f in hosts.items():
    check(TU.site_of(h) or h in TU.BROWSER_ONLY, (h, f, "contacts a website the page doesn't list"))
for h in ("evil.com", "notpathofexile.com", "pathofexile.com.evil.com", "xpoe.ninja", "discord.com.evil.io"):
    check(TU.site_of(h) is None, (h, "isn't one of ours"))
for h in ("www.pathofexile.com", "fr.pathofexile.com", "web.poecdn.com", "poe.ninja", "api.github.com", "release-assets.githubusercontent.com",
          "objects.githubusercontent.com", "pobb.in", "discord.com", "canary.discord.com"):
    check(TU.site_of(h), h)
check(all(s.why and s.sent for s in TU.SITES), "each says why, and what it's told")

# ---- one damaged certificate in Windows' own list makes Python (up to 3.12 at least) refuse every secure connection, because it hands the whole list over at once. The app
# sets up its notes on websites before the window is there, so up to 0.23.0 it didn't even open. It has to open always, and the good certificates have to work
import base64, contextlib, http.server, ssl, threading
ONE, TWO, CUT = (base64.b64decode(c) for c in (        # made-up authorities, only their public part; the third is cut off below
    "MIIBiDCCAS+gAwIBAgIUVG9y0B1jPNXMWtSdwnui1EywNAswCgYIKoZIzj0EAwIwETEPMA0GA1UEAwwGVGVzdCAxMCAXDTI2MTIyNjA0MDQ0OFoYDzIxMjYxMjAyMDQwNDQ4WjARMQ8wDQYDVQQDDAZUZXN0IDEwWTATBgcqhkjOPQIBBggqhkjOPQMBBwNCAAQ7FRv/xciGJvaSiFlcQa/1GiTue6zg6Z/JdxvuD7wrlDvJS4iC7WL39tDROmsOrD5/73mUuV9WSfL90PfEo9yuo2MwYTAdBgNVHQ4EFgQUDnV8tN54ACWiwwmBY4CNKEnJ/BEwHwYDVR0jBBgwFoAUDnV8tN54ACWiwwmBY4CNKEnJ/BEwDwYDVR0TAQH/BAUwAwEB/zAOBgNVHQ8BAf8EBAMCAgQwCgYIKoZIzj0EAwIDRwAwRAIgBIu9Vd6KKe4eJYeQhqAyhCr0aylqW83kctesgv/FbF8CIC4q7707p0klhkz2idEHAQJpQdfRfxuoqOea2duCbgM/",
    "MIIBiTCCAS+gAwIBAgIUR4m6A+6VKVlJxG8MpDV9Eko2QJwwCgYIKoZIzj0EAwIwETEPMA0GA1UEAwwGVGVzdCAyMCAXDTI2MTIyNjA0MDQ0OFoYDzIxMjYxMjAyMDQwNDQ4WjARMQ8wDQYDVQQDDAZUZXN0IDIwWTATBgcqhkjOPQIBBggqhkjOPQMBBwNCAAQzcNEKZyHWkQU3UirPQkFtp1AfBZQ2MVdS5XPB8dw82OKGL+kvd9rWw1ODcvqPzZJvPq13EiyF4pOBx11QQ2QYo2MwYTAdBgNVHQ4EFgQUrTggmGDOfGQyta49K/Ocldyf3LYwHwYDVR0jBBgwFoAUrTggmGDOfGQyta49K/Ocldyf3LYwDwYDVR0TAQH/BAUwAwEB/zAOBgNVHQ8BAf8EBAMCAgQwCgYIKoZIzj0EAwIDSAAwRQIgd4BjXpPgM1yJsEodaqE76//OWhrpAFRaz3dTHTKiClYCIQCrXwZL20Sg2ZqcEzPT7iEY4jaIPoPOM+gnKGa/p24hiw==",
    "MIIBiTCCAS+gAwIBAgIUeEguYzzegHCL/Tti66VnGLHIW6gwCgYIKoZIzj0EAwIwETEPMA0GA1UEAwwGVGVzdCAzMCAXDTI2MTIyNjA0MDQ0OFoYDzIxMjYxMjAyMDQwNDQ4WjARMQ8wDQYDVQQDDAZUZXN0IDMwWTATBgcqhkjOPQIBBggqhkjOPQMBBwNCAARwHjBnkd6+BUX26z9lCLAqY982awFuWVedmXR6sVK24NfuEHtzGhHkmFWdqbvOpVUz377lw/uEW2l1rTcpw9Dfo2MwYTAdBgNVHQ4EFgQUlytMMSkahpf1UlBFMC42JWe9yaYwHwYDVR0jBBgwFoAUlytMMSkahpf1UlBFMC42JWe9yaYwDwYDVR0TAQH/BAUwAwEB/zAOBgNVHQ8BAf8EBAMCAgQwCgYIKoZIzj0EAwIDSAAwRQIgVNF2phK0q/3V2hcaMHsmmhR8v1LbmiEdHilk+fed7CkCIQCUtv8d1onDeCUPTFsnue2LPhxNA6qETDeJuRxZT3yNBA=="))
BAD = CUT[:200]
@contextlib.contextmanager
def windows_has(*certificates):
    """Python as on Windows, with these certificates in Windows' list."""
    for_mail = (CUT, "x509_asn", {"1.3.6.1.5.5.7.3.4"})                                                      # one that isn't for websites: never taken
    with mock.patch.object(ssl, "enum_certificates", lambda store: [(c, "x509_asn", True) for c in certificates] + [for_mail] if store == "ROOT" else [], create=True), \
            mock.patch.object(sys, "platform", "win32"):
        yield
names = lambda context: sorted(dict(x[0] for x in c["subject"])["commonName"] for c in context.get_ca_certs() if dict(x[0] for x in c["subject"]).get("commonName", "").startswith("Test "))
urllib.request._opener = None
with windows_has(ONE, BAD, b"", TWO):
    check(TU.watch() is True and urllib.request._opener is not None, "a damaged certificate: the app opens, and its requests are noted")
    context = ssl.create_default_context()
    check(names(context) == ["Test 1", "Test 2"], ("the good ones count, also behind the damaged one", names(context)))
    check(context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname, "every website is still checked")
with windows_has(BAD): check(TU.watch() is True and names(ssl.create_default_context()) == [], "only damaged ones: nothing counts as good")
with windows_has(ONE, TWO): check(TU.watch() is True and names(ssl.create_default_context()) == ["Test 1", "Test 2"], "a healthy PC, as before")
# the same outcome from a setting: some programs ask for the keys of secure connections in a file that Python may not be allowed to write
with mock.patch.dict(os.environ, {"SSLKEYLOGFILE": os.path.join(tempfile.mkdtemp(), "not there", "keys.txt")}):
    check(TU.watch() is True and "SSLKEYLOGFILE" not in os.environ, "a file for the keys that can't be written: the app goes without it")
keys_ = os.path.join(tempfile.mkdtemp(), "keys.txt")
with mock.patch.dict(os.environ, {"SSLKEYLOGFILE": keys_}): check(TU.watch() is True and os.environ["SSLKEYLOGFILE"] == keys_, "one that can be written stays as it is")
def refuse(*a, **k): raise ssl.SSLError("[ASN1: NOT_ENOUGH_DATA] not enough data")
urllib.request._opener = None
with mock.patch.object(ssl, "_create_default_https_context", refuse), mock.patch.object(ssl, "create_default_context", refuse):
    check(TU.watch() is False and urllib.request._opener is None, "whatever else Python refuses: nothing is changed, and nothing is raised")
    check(m.App(), "and the app opens")
# real connections: to a website with a good certificate, and never to one with a stranger's, or with one for another name
d, made = tempfile.mkdtemp(), False
def openssl(*what): subprocess.run(["openssl", *what], cwd=d, check=True, capture_output=True, stdin=subprocess.DEVNULL)
try:
    for who, name in (("ours", "DNS:localhost"), ("stranger", "DNS:localhost"), ("other", "DNS:somewhere.else")):
        by = "ours" if who == "other" else who                                                               # who vouches for it
        if by == who: openssl("req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-keyout", who + ".ca.key", "-out", who + ".ca", "-days", "2", "-subj", "/CN=Authority " + who, "-addext", "keyUsage=critical,keyCertSign")
        openssl("req", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-keyout", who + ".key", "-out", who + ".csr", "-subj", "/CN=localhost")
        open(os.path.join(d, who + ".ext"), "w").write(f"subjectAltName={name}\nbasicConstraints=CA:FALSE\nauthorityKeyIdentifier=keyid\n")
        openssl("x509", "-req", "-in", who + ".csr", "-CA", by + ".ca", "-CAkey", by + ".ca.key", "-CAcreateserial", "-days", "2", "-extfile", who + ".ext", "-out", who + ".crt")
    made = True
except (OSError, subprocess.CalledProcessError) as e:
    print("note: no openssl that works here, so no real connection was tried:", e)
if made:
    class Page(http.server.BaseHTTPRequestHandler):
        def do_GET(s): s.send_response(200); s.end_headers(); s.wfile.write(b"hello")
        def log_message(s, *a): pass
    def website(who):
        site, secure = http.server.HTTPServer(("127.0.0.1", 0), Page), ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        secure.load_cert_chain(os.path.join(d, who + ".crt"), os.path.join(d, who + ".key"))
        site.socket = secure.wrap_socket(site.socket, server_side=True); site.handle_error = lambda *a: None
        threading.Thread(target=site.serve_forever, daemon=True).start()
        return f"https://localhost:{site.server_port}/"
    der = ssl.PEM_cert_to_DER_cert(open(os.path.join(d, "ours.ca")).read())
    with mock.patch.dict(os.environ, {"no_proxy": "localhost", "NO_PROXY": "localhost"}), windows_has(ONE, BAD, der):
        check(TU.watch() is True, "...")
        check(urllib.request.urlopen(website("ours"), timeout=20).read() == b"hello", "a website with a good certificate loads")
        for who, why in (("stranger", "unable to get local issuer"), ("other", "Hostname mismatch")):
            try: urllib.request.urlopen(website(who), timeout=20); check(False, (who, "is let through"))
            except urllib.error.URLError as e: check(isinstance(e.reason, ssl.SSLCertVerificationError) and why in str(e.reason), (who, e.reason))
urllib.request._opener = None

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
    check('"Save filter..."' in text and "asks you where to save" in text and "nothing into the game's folder" in text and "Write filter" not in text, ("the loot filter: only where the player says", text))
else:
    check('"Write filter"' in text and "into the game's filter folder" in text and "Save filter" not in text, ("the loot filter goes into the game's folder", text))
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
