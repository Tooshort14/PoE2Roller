# The Safe edition: started as Safe, the program must never click, press keys or move the mouse. A recording fake
# input library is planted anyway, then every run, test, chat, reprice and hotkey path is tried: nothing may reach
# it. Also: hidden pages, the copy-only replies, the updater's Safe files and the Safe release zip.
import os, json, time, zipfile, tempfile, re, subprocess, importlib, queue as _queue
os.environ["POE2ROLLER_EDITION"] = "safe"
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1

check(m.SAFE and m.EDITION == "safe" and m.pyautogui is None and m.INPUT_ERROR is None, "Safe start without pyautogui")
check(m.APP_NAME == "Rolls of Exile Safe", m.APP_NAME)
a = m.App()
a.clog.enabled = False

# every press, click and move lands here
pg.keyDown = lambda *k, **kw: actions.append(("keyDown",) + k)
pg.keyUp = lambda *k, **kw: actions.append(("keyUp",) + k)
pg.press = lambda *k, **kw: actions.append(("press",) + k)
pg.size = lambda: (1920, 1080)
m.pyautogui = pg
actions.clear()

# pages: the automation pages are built but never listed
pages = {p["text"]: p for p in a.tabs._pages}
for name in m.SAFE_HIDDEN:
    check(name in pages and pages[name]["hidden"], f"{name} hidden")
for name in ("Home", "Craft planner", "Item check", "Vaal", "Search regex", "Prices", "Sales", "My shop", "Hotkeys",
             "Settings", "Map tracker"):
    check(name in pages and not pages[name]["hidden"], f"{name} shown")
cur = a.tabs._cur
a.tabs.select(pages["Chaos spam"]["widget"])
check(a.tabs._cur is cur, "a hidden page can't be opened")
check(all(n not in m.AUTO_PAGES for n, _d in a.SAFE_TILES), "Home tiles")
check([x[0] for x in a._hk_actions()] == ["odds"], "Hotkeys page: only the craft odds key")

# every way in to a run, a test, a chat command or a reprice
a.sales = [{"who": "Buyer1", "item": "Thing", "price": "1 div", "left": 3, "top": 4, "time": "12:00"}]
a.shop_rows = [{"id": "x1", "new": 7, "title": "Doom Song", "status": "undercut", "reason": "", "amount": 9,
                "currency": "chaos", "mk": None, "hours": 1, "my": 9}]
calls = []
for kind in (None, "chaos", "ta", "wr", "pl", "sc", "bn"):
    calls.append(("start", lambda k=kind: a.start(from_hotkey=True, kind=k)))
for name in ("test_positions", "ta_test_positions", "wr_test_positions", "pl_test_positions", "test_read",
             "_shop_reprice", "open_wizard", "bn_read", "bn_test_positions"):
    calls.append((name, getattr(a, name)))
calls.append(("pick_position", lambda: a.pick_position("Chaos Orb", "orb_x", "orb_y")))
for act, _l, _w in a.HK_ACTIONS + (("kick", "", ""),):
    calls.append((f"chat {act}", lambda act=act: a._chat_action(act, from_game=True)))
# My regex on the rollers (2026-12-22): its page is hidden here, and its Test button and runs never start anyway
for kind in ("chaos", "ta", "wr"):
    a.vars[f"{kind}_goal"].set("regex")
    a.rxg[kind].set_text('"maximum life"')
    calls.append((f"my regex test {kind}", a.rxg[kind].test))
    calls.append((f"my regex start {kind}", lambda k=kind: a.start(from_hotkey=True, kind=k)))
started = []
a._countdown = lambda n, then, msg: started.append(msg)
for name, fn in calls:
    try:
        fn()
    except Exception as e:
        print("note:", name, "raised", type(e).__name__, e)
check(not started, ("nothing even counts down to a read or a run", started))
a.vars["rx_saved"].set('{"Mine": {"mode": "Own", "text": "\\"maximum life\\""}}')
a._rx_saved_refresh(select="Mine"); a._rx_load_saved()
note = a.rx_saved_note.config.call_args.kwargs["text"]
check("own regex" in note and "roller" not in note, ("no word of the rollers here", note))
a._omens = {"Omen": True}
for name, args in (("_copy_at", (1, 2, {})), ("_click_at", (1, 2, "left", {})), ("_apply_orb", (1, 2, 3, 4, {})),
                   ("_use_chaos", ({},)), ("_hold_orb", ()), ("_drop_orb", (True,)), ("_send_chat", (["/hideout"],)),
                   ("_read_result_raw", (1, 2, "", {})), ("_ctrl_click", (1, 2, {"dry_run": False})),
                   ("_omen_switch", ("Omen", True, {"pos": {"Omen": (1, 2)}})), ("_omens_seen", ([], {})),
                   ("_omens_off", (("DONE", "", ""), {"pos": {"Omen": (1, 2)}}))):
    try:
        getattr(a, name)(*args)
        check(False, f"{name} should refuse in Safe")
    except RuntimeError as e:
        check("Safe edition" in str(e), name)
# every key the player could press, and the queue they feed
class K:
    def __init__(s, n): s.name = n
for n in set(m.HOTKEYS.values()) | set(a.HK_KEYS) | {"f1", "f2", "f3", "f4", "f5", "f8", "f9", "f10", "f6", "f7"}:
    a._on_key(K(n))
time.sleep(0.6)
msgs = []
while True:
    try:
        msgs.append(a.q.get_nowait())
    except _queue.Empty:
        break
kinds = {(x[0], x[1] if len(x) > 1 and isinstance(x[1], str) else "") for x in msgs}
check(not any(k == "hotkey" and v in ("start", "pause", "stop") for k, v in kinds), f"run keys ignored: {kinds}")
for x in msgs:
    if x[0] == "hotkey" and x[1] in ("check", "price"):
        a.check_hovered(price=x[1] == "price")
    elif x[0] == "chat_key":
        a._chat_action(x[1], from_game=True)
time.sleep(0.6)
check(actions == [], f"nothing pressed, clicked or moved: {actions[:5]}")

# the item keys read what the player copied
ITEM = "Item Class: Rings\nRarity: Rare\nVortex Loop\nSapphire Ring\n--------\nItem Level: 79\n--------\n"
clip["t"] = ITEM
while not a.q.empty():
    a.q.get_nowait()
a.check_hovered()
a.odds_hovered()
got = [a.q.get_nowait() for _ in range(2)]
check(got[0][0] == "check" and "Vortex Loop" in got[0][1] and got[1][0] == "odds", got)
check(actions == [], "reading the clipboard presses nothing")

# replies and prices go on the clipboard
a.sl_note = mock.MagicMock()
a._chat_action("invite")
check(clip["t"] == "/invite Buyer1", clip["t"])
a._chat_action("trade")
check(clip["t"] == "/tradewith Buyer1", clip["t"])
a._chat_action("thanks")
check(clip["t"] == "@Buyer1 Thanks!", "thanks: only the whisper, no second command")
a.sh_tree = mock.MagicMock(); a.sh_tree.selection.return_value = ()
a.sh_note = mock.MagicMock()
a._shop_copy_price()
check(clip["t"] == "7" and "x1" in a._shop_done, clip["t"])
check(actions == [], "copy buttons press nothing")

# updater: the Safe edition only takes the Safe files
import poe2_update as UP
rel = {"tag_name": "v9.9.9", "body": "", "html_url": "u", "assets": [
    {"name": n, "browser_download_url": "https://x/" + n} for n in
    ("PoE2Roller.exe", "PoE2Roller.exe.sha256", "PoE2Roller-9.9.9.zip", "PoE2Roller-9.9.9.zip.sha256",
     "PoE2Roller-Safe.exe", "PoE2Roller-Safe.exe.sha256", "PoE2Roller-Safe-9.9.9.zip",
     "PoE2Roller-Safe-9.9.9.zip.sha256")]}
class R:
    def __enter__(s): return s
    def __exit__(s, *a): pass
    def read(s): return json.dumps(rel).encode()
with mock.patch.object(UP, "_get", lambda url, timeout=12: R()):
    full, safe = UP.fetch_latest_release(platform="win32"), UP.fetch_latest_release(edition="safe", platform="win32")
check(full["exe_url"].endswith("/PoE2Roller.exe") and full["zip_url"].endswith("/PoE2Roller-9.9.9.zip"), full)
check(safe["exe_url"].endswith("/PoE2Roller-Safe.exe") and safe["zip_url"].endswith("/PoE2Roller-Safe-9.9.9.zip")
      and safe["zip_sha"].endswith("Safe-9.9.9.zip.sha256"), safe)
rel["assets"] = rel["assets"][:4]                     # an older release with only the full files
with mock.patch.object(UP, "_get", lambda url, timeout=12: R()):
    old = UP.fetch_latest_release(edition="safe", platform="win32")
check(old["exe_url"] is None and old["zip_url"] is None, "Safe never falls back to the full files")

# the Safe release zip (from the committed files)
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
tracked = subprocess.run(["git", "-C", root, "ls-files"], capture_output=True, text=True).stdout.split()
if "poe2_edition.py" in tracked:
    import importlib.util
    spec = importlib.util.spec_from_file_location("mrz", os.path.join(root, "tools", "make_release_zip.py"))
    mrz = importlib.util.module_from_spec(spec); spec.loader.exec_module(mrz)
    out = tempfile.mkdtemp()
    paths = mrz.main(out)
    by = {os.path.basename(p): p for p in paths}
    safe_zip = next(p for n, p in by.items() if n.startswith("RollsOfExile-Safe-"))
    full_zip = next(p for n, p in by.items() if n.startswith("RollsOfExile-") and "Safe" not in n)
    check(len(paths) == 4, paths)                       # the two editions, and each again under the old name
    with zipfile.ZipFile(safe_zip) as z:
        names = z.namelist()
        check(all(n.startswith("RollsOfExile-Safe/") for n in names), names[:3])
        ed = z.read("RollsOfExile-Safe/poe2_edition.py").decode()
        check('EDITION = "safe"' in ed and "environ" not in ed, ed)
        for f in ("requirements.txt", "Start-RollsOfExile.ps1", "Start_RollsOfExile.command"):
            check("pyautogui" not in z.read("RollsOfExile-Safe/" + f).decode(), f)
        files = UP.zip_files(safe_zip)
        check("poe2_edition.py" in files, "an update writes the edition file")
    with zipfile.ZipFile(full_zip) as z:
        check("pyautogui" in z.read("RollsOfExile/requirements.txt").decode(), "full zip unchanged")
        check("environ" in z.read("RollsOfExile/poe2_edition.py").decode(), "full edition file")
else:
    print("note: poe2_edition.py not committed yet: release zip not checked")

print(ok, "checks passed")
