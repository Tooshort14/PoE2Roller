# The app's pages in a game in another language: every button and key that takes a copied item, in all ten languages. (tests/smoke_lang.py: are the items read right?)
# Run: python tests/smoke_languages.py
import os
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__, encoding="utf-8").read().split("a=m.App()")[0])
sys.path.insert(0, os.path.dirname(__file__))
import re, time
import poe2_lang as LN, poe2_affixes as AX
from other_language import other
ROOT = os.path.dirname(os.path.dirname(__file__))
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1
with open(os.path.join(ROOT, "tests", "real_items.txt"), encoding="utf-8") as f:
    ITEMS = f.read().strip("\n").split("\n=====\n")
ITEM = AX.plain_copy(next(t for t in ITEMS if "Item Class: Rings" in t and "Rarity: Rare" in t))
GAMES = {"English": ITEM, **{lang: other(ITEM, LN.words(os.path.join(ROOT, "data"), lang), lang) for lang in LN.RARITY if lang != "English"}}
BASE_ = AX.parse_item(ITEM)
a = m.App(); a.clog.enabled = False; a._save_config = lambda **k: None
says = lambda lbl: lbl.config.call_args.kwargs.get("text") if lbl.config.call_args else ""
def answers(kind, seconds=3):
    """What the app's own thread sends to the window, and after how many seconds."""
    start = time.time()
    while time.time() < start + seconds:
        try: msg = a.q.get(timeout=.05)
        except queue.Empty: continue
        if msg[0] == kind: return msg[1], time.time() - start
    return "", 99
logs = []; a._log = lambda text, *x, **k: logs.append(text)
picker = m.StatPicker(a)
for lang, item in GAMES.items():
    # ---- a button that takes the item from the clipboard
    a.clipboard_get = picker.clipboard_get = lambda: item
    clip["t"] = item
    a.chk_title = mock.MagicMock(); a.check_clipboard()
    check("Topaz Ring" in says(a.chk_title), (lang, "Item check, Read clipboard", says(a.chk_title)))
    a.vl_note = mock.MagicMock(); a.vars["vaal_cls"].set("Boots"); a._vaal_from_clipboard()
    check(a.vars["vaal_cls"].get() == "Rings" and "From the copied item" in says(a.vl_note), (lang, "Vaal page", says(a.vl_note)))
    picker.cls = "Bows"; logs.clear(); picker._class_from_clipboard()
    check(picker.cls == "Rings" and not logs, (lang, "the stats window: the item type from the clipboard", picker.cls, logs))
    a._en_clip()                                          # the Build page: what is translated already isn't an item from an English game
    check(a._game_lang == lang, (lang, "the game's language after the Build page read an item", a._game_lang))
    # ---- F6, F7, F11: the item is taken as soon as the game has copied it, not after a wait for English words
    pg.hotkey = lambda *k: clip.__setitem__("t", item)
    for name, key, kind in (("F6", a.check_hovered, "check"), ("F7", lambda: a.check_hovered(price=True), "check_price"), ("F11", a.odds_hovered, "odds")):
        clip["t"] = ""; a.q.queue.clear(); key(); text, took = answers(kind)
        check("Topaz Ring" in text and took < .6, (lang, name, round(took, 2), text[:60]))
    # ---- Safe: the player copied it, then pressed F6
    clip["t"] = item; logs.clear()
    check(a._clipboard_item() == item and not logs, (lang, "Safe says that nothing was copied", logs))
    # ---- an item pasted where a search text belongs
    box = a.rxg["wr"]; box.note = mock.MagicMock(); a.vars["wr_rx"].set(""); box.paste()
    check(not box.text() and "an item" in says(box.note), (lang, "an item in the My regex box", box.text()[:40]))
clip["t"] = "hello"; logs.clear(); a._clipboard_item(); check(logs and "Nothing copied" in logs[0], "no item: Safe says so")
print(ok, "checks passed")
