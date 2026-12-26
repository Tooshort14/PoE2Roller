# The app's pages in a game in another language: every button and key that takes a copied item, in all ten languages. (tests/smoke_lang.py: are the items read right?)
# Run: python tests/smoke_languages.py
import os
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__, encoding="utf-8").read().split("a=m.App()")[0])
sys.path.insert(0, os.path.dirname(__file__))
import json, re, time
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
# ---------------------------------------------------------------- the log of a Korean game: the language is known from the first place on, and what can't be read is "?", not 0
import poe2_clientlog as LG
a = m.App(); a.clog.enabled = False; a._save_config = lambda **k: None; a.after = lambda *x: None
a.maps = LG.MapTracker(None); a._log = lambda text, *x, **k: logs.append(text); a.lang_note = mock.MagicMock()
for w_ in ("mp_now", "mp_now_sub", "mp_log_btn", "mp_tree", "mp_note"): setattr(a, w_, mock.MagicMock())
a.mp_tiles = {k: mock.MagicMock() for k in ("maps", "avg", "per_hour", "deaths")}
I = "2026/12/26 11:08:13 2627890 775ae813 [INFO Client 10692] "
line = lambda text: a._log_event(LG.parse_line(I.replace("INFO", "DEBUG") + text if text.startswith("Gen") else I + text))
line('Generating level 79 area "MapWillow" with seed 7'); a._mp_tick(once=True)
check(says(a.mp_tiles["deaths"]) == "0" and "0 deaths" in says(a.mp_now_sub), "an English game so far: 0 deaths is known")
line("[SCENE] Set Source [버드나무]"); a._poll(); a._mp_tick(once=True)
check((a.vars["game_lang"].get(), a._game_lang, says(a.lang_note)) == ("한국어",) * 3, ("the game's language, before any item was copied", a.vars["game_lang"].get(), a._game_lang))
check(says(a.mp_tiles["deaths"]) == "?" and "unknown" in says(a.mp_now_sub) and "0 death" not in says(a.mp_now_sub) and "한국어" in says(a.mp_note), (says(a.mp_tiles["deaths"]), says(a.mp_now_sub)))
line(": Me님이 사망했습니다."); a._mp_tick(once=True)
check(says(a.mp_tiles["deaths"]) == "1" and "1 death " in says(a.mp_now_sub), ("one was read: it counts", says(a.mp_now_sub)))
for place, lang in (("Сад", "Русский"), ("ป่า", "ไทย"), ("ヤナギの森", "日本語"), ("Twisted Hideout", None), ("沼地", None), ("Forêt", None)):      # those letters aren't one language's
    before = a._game_lang; line(f"[SCENE] Set Source [{place}]"); a._poll(); check(a._game_lang == (lang or before), (place, a._game_lang))
a._tr(ITEM); a._poll(); check(a._game_lang == "English" and a.maps.foreign is False, "an item says it better: an English one, an English game")
a._poll(); a.maps.seen_death = False
a._mp_fill_history(); LG.history = lambda *x: [{"start": "x", "area": "MapWillow", "level": "79", "minutes": "2", "deaths": "", "entries": "1"}, {"start": "y", "area": "MapCrypt", "deaths": "3"}]
a._mp_fill_history(); rows = [c.kwargs["values"][4] for c in a.mp_tree.insert.call_args_list[-2:]]; check(rows == ["3", "?"], ("HISTORY", rows))
clip["t"] = "hello"; logs.clear(); a._clipboard_item(); check(logs and "Nothing copied" in logs[0], "no item: Safe says so")

# the game's language is known as soon as the log is found: what it wrote before the app was started says it, so nothing has to be copied first
import tempfile
path = os.path.join(tempfile.mkdtemp(), "KakaoClient.txt")
def log(*lines):
    with open(path, "w", encoding="utf-8", newline="") as f: f.write("".join((I + x if not x.startswith("Gen") else I.replace("INFO", "DEBUG") + x) + "\r\n" for x in lines))
    a._game_speaks("English"); a._poll(); a.q.put(("log_path", path)); a._poll(); a._poll(); return a.vars["game_lang"].get(), a._game_lang
OLD = ['Generating level 79 area "MapWillow" with seed 7', "[SCENE] Set Source [버드나무]"]
check(log(*OLD, "Connecting...", "[SCENE] Set Source [(null)]", *["Doodad hash: 5"] * 3000) == ("한국어",) * 2, ("a Korean game, seen in the log", a._game_lang))
check(log(*OLD, "[SCENE] Set Source [Willow]") == ("English",) * 2, "Latin letters since then: nothing is known, so it stays")
check(log("[SCENE] Set Source [Сад]") == ("Русский",) * 2 and log("Connecting...") == ("English",) * 2 and LG.last_scene("/nowhere") == "", "Russian; nothing in it; no file")
with open(path, "wb") as f: f.write("\n".join([I + "버" * 9000] * 30 + [I + OLD[1], ""]).encode("utf-8"))
check(LG.last_scene(path) == "버드나무", "only its end is read, from anywhere in a letter")

# ---------------------------------------------------------------- search texts: in the language of the game, on every page that hands one out (is each text right? tests/smoke_search.py)
import poe2_regex as RX, poe2_tools as TL, poe2_voice as VO, poe2_guide as GD
ko_name = lambda english: next(k for k, v in LN.words(os.path.join(ROOT, "data"), "한국어").d["items"].items() if v == english)
KOREAN = open(os.path.join(ROOT, "tests", "real_korean.txt"), encoding="utf-8").read().strip("\n").split("\n=====\n")
class Lbl:
    def __init__(s, text=""): s.kw = {"text": text}
    def config(s, **k): s.kw.update(k)
    configure = config
    def cget(s, k): return s.kw.get(k, "")
    def grid(s): pass
    grid_remove = grid
class Box:
    """A text box or an entry: only what is in it."""
    def __init__(s): s.v = ""
    def get(s, *x): return s.v
    def delete(s, *x): s.v = ""
    def insert(s, i, t, *x): s.v += t
a = m.App(); a.clog.enabled = False; a._save_config = lambda **k: None; a.after = lambda *x, **k: None; a._log = lambda text, *x, **k: logs.append(text)
a.rx_out, a.rx_note, a.rx_count, a.rx_hint, a.vl_rx, a.vl_rx_note, a.vl_note, a.rx_saved_note = Box(), Lbl(), Lbl(), Lbl(), Box(), Lbl(), Lbl(), Lbl()
def game(lang):
    a._game_speaks(lang); a._poll()
W, T_ = a.mapmods["Waystones"], a.mapmods["Tablet"]
key = lambda M, start: next(k for k, f in M.by_key.items() if f["text"].startswith(start))
shock, chill, box1 = key(W, "Area has patches of Shocked"), key(W, "Area has patches of Chilled"), key(T_, "Map contains an additional Strongbox")
fams = a.affixes.families("Jewels"); cold = next(f for f in fams if f.label() == "#% increased Cold Damage")
way = {"mode": "Waystones", "sel": {shock: "want"}, "any": "Any", "mins": {}}
gear = {"mode": "Gear", "cls": "Jewels", "sel": {f"{cold.affix}|{cold.family}": "T1 only"}, "any": "Any"}
ENGLISH = [a._rx_entry_text(x) for x in (way, dict(way, mins={"rarity": 30}), gear)]
check(ENGLISH[0] == (W.regex([shock]), []) and "Item Rarity: +45%" in ENGLISH[1][1][0] and ENGLISH[2] == (f'"{TL.stat_regex(cold, ("T1",), fams)}"', []), ("English stays as it was", ENGLISH))
a.vars["rx_mode"].set("Waystones"); a.rx_sel["Waystones"] = {shock: "want"}; a._rx_mode_changed()
a.vars["rx_saved"].set(json.dumps({"No shock": dict(way, sel={shock: "avoid"}, text="old"), "Cold": dict(gear, text="old"), "Mine": {"mode": "Own", "text": "생명력|저항"}}))
a.vaal_targets, a.vars["vaal_cls"] = ["CorruptionChaosResistance1"], Var("Rings"); a._vaal_refresh(); check(a.vl_rx.get() == '"to ch"' and "check the red line." in a.vl_rx_note.cget("text"), a.vl_rx.get())
check(a.rx_out.get() == ENGLISH[0][0], a.rx_out.get())
pool = GD.Pool(a.pool.data["Rings"]["Topaz Ring"], 82); life = GD.make_want(pool, "prefix", "IncreasedLife", 2, "+# to maximum Life")
class Policy: goal = GD.Goal([(1, [life])])
Policy.pool = pool
class Helper: _light, _tell = m.GuideHelper._light, m.GuideHelper._tell
h = Helper(); h.app, h.policy, h.item, h.verdict = a, Policy, None, Lbl()
put = []; a._clip_put = put.append
for lang in [x for x in GAMES if x != "English"] + ["English"]:
    game(lang); w = LN.words(os.path.join(ROOT, "data"), lang); note = lambda: a.rx_note.cget("text")
    lines = {i: x[1].split(" / ") for i, x in w.names.items()} if w else {}
    if not w:
        check([a._rx_entry_text(x) for x in (way, dict(way, mins={"rarity": 30}), gear)] == ENGLISH and a.rx_out.get() == ENGLISH[0][0] and a.vl_rx.get() == '"to ch"', ("back in English: as before", a.rx_out.get()))
        check(lang not in note() and a.rx_saved_text("Cold") == ENGLISH[2][0], note())
        continue
    text, notes = a._rx_entry_text(way)
    mod = W.by_key[shock]["tiers"][0]["id"]
    check(RX.Search(text).terms[0].find(lines[mod]) and text != ENGLISH[0][0] and any(lang in n for n in notes), (lang, "a waystone mod", text, notes))
    check(a.rx_out.get() == text and lang in note(), (lang, "the page shows the new text as soon as the language is known", a.rx_out.get(), note()))
    top = next(k for k, v in w.d["labels"].items() if v == "Item Rarity:")
    text, notes = a._rx_entry_text(dict(way, mins={"rarity": 30})); check(any(re.search(t.rx, f"{top} +37%") for t in RX.Search(text).terms) and any(f"{top} +45%" in n for n in notes), (lang, text, notes))
    text, _n = a._rx_entry_text(gear); mod = cold.rows(("T1",))[0]["Mod ID"]
    check(RX.Search(text).terms[0].find([re.sub(r"\((\d+)-(\d+)\)", r"\2(\1-\2)", x) for x in lines[mod]]), (lang, "a stat", text))
    check(a.rx_saved_text("Cold") == text and a.rx_saved_text("No shock").startswith('"!') and "old" not in a.rx_saved_text("No shock") and a.rx_saved_text("Mine") == "생명력|저항", (lang, "saved searches are made again, an own one stays"))
    a.rxg["chaos"].pick_saved(a._rx_saved_label("Cold", {"mode": "Gear", "cls": "Jewels"})); check(a.vars["chaos_rx"].get() == text, (lang, "My regex takes it from the saved ones", a.vars["chaos_rx"].get()))
    a.rx_tree.identify_row = lambda y: shock; a._rx_hover_iid = None; a._rx_hover(mock.MagicMock()); check(f'searched as "{a._native().maps["Waystones"].snippet(shock)}"' in a.rx_hint.cget("text"), (lang, a.rx_hint.cget("text")))
    a.vars["rx_mode"].set("Gear"); a.vars["rx_gear_class"].set("Jewels"); a._rx_mode_changed(); a.vars["rx_mode"].set("Waystones"); a._rx_mode_changed()
    find = re.compile(a.vl_rx.get().strip('"')).search; mod = "CorruptionChaosResistance1"
    check(a.vl_rx.get() != '"to ch"' and any(map(find, lines[mod])) and lang in a.vl_rx_note.cget("text") and "check the red line." in a.vl_rx_note.cget("text"), (lang, "Vaal page", a.vl_rx.get(), a.vl_rx_note.cget("text")))
    put.clear(); h._light(); check(len(put) == 1 and "Copied" in h.verdict.cget("text") and "maximum Life" in h.verdict.cget("text") and any(n in put[0] for n in w.names[sorted(life.ids)[0]][0].split("|")), (lang, "Safe's live helper", put, h.verdict.kw))
# two mods with the same words: the page says so, for wanted and for kept out ones
game("한국어"); twin = key(T_, "Map contains (1-2) additional Strongboxes")
for how, said in (("want", "Also finds"), ("avoid", "Also keeps out")):
    _t, notes = a._rx_entry_text({"mode": "Tablet", "sel": {box1: how}, "any": "Any"}); check(any(n.startswith(said) and "additional Strongboxes" in n for n in notes), (how, notes))
check(not any("Also" in n for n in a._rx_entry_text({"mode": "Tablet", "sel": {box1: "want", twin: "want"}, "any": "Any"})[1]), "both are wanted: nothing to say")
# a roll of the next tier that is as high as a wanted one: said in every language
flat = next(f for f in a.affixes.families("Bows") if f.label() == "Adds # to # Physical Damage")
check("High T2 rolls are found too: Adds # to # Physical Damage." in a._rx_entry_text({"mode": "Gear", "cls": "Bows", "sel": {f"{flat.affix}|{flat.family}": "T1 only"}, "any": "Any"})[1], "T2 up to T1")
# the player's own text on show stays there
a.rx_own = "생명력|저항"; a._rx_show_text(a.rx_own); game("Deutsch"); check(a.rx_out.get() == "생명력|저항", a.rx_out.get()); a.rx_own = ""
# the search boxes take the game's words, too: the lists are in English
game("한국어"); a.rx_q.set("감전"); a.rx_tree.insert.reset_mock(); a._rx_fill(); got = [c.kwargs.get("iid") for c in a.rx_tree.insert.call_args_list]; check(shock in got and chill not in got, got); a.rx_q.set("")
picker = m.StatPicker(a); picker._select_class("Rings"); picker.search_var.set("생명력 최대치"); picker._fill(); got = {f.label() for f in picker.shown}; check("+# to maximum Life" in got and "+# to maximum Mana" not in got, got)
picker.search_var.set("+130 zu maximalem Leben"); picker._fill(); check(picker.shown == [], "that's German: nothing in a Korean game")
picker.search_var.set("생명력 최대치 +130"); picker._fill(); check({f.label() for f in picker.shown} == {"+# to maximum Life"}, ("a pasted line, with its number", [f.label() for f in picker.shown])); picker.search_var.set("")
menu = m.BaseMenu(picker, mock.MagicMock(), a.pool, "Rings", "", lambda b: None); got = menu._groups(["토파즈"]); check(sum(got.values(), []) == ["Topaz Ring"] and sum(menu._groups(["topaz"]).values(), []) == ["Topaz Ring"], ("the bases", got))
a.mk_find, a.mk_tree, a.mk_rates, a.mk_age = Var("신성한"), mock.MagicMock(), Lbl(), Lbl(); a.book.prices, a._mk_pays = {"divine orb": 1.0, "chaos orb": .1}, lambda: None; a._mk_fill()
check([c.kwargs["values"][0] for c in a.mk_tree.insert.call_args_list] == ["Divine Orb"], ("the exchange's prices", a.mk_tree.insert.call_args_list))
# stat lines without an item around them, from a chat or a guide: the buttons that take those know the game's words, too
LINES = "생명력 최대치 +130(120-139)\n화염 저항 +42%\n그냥 글"
for text in (LINES, "+130(120-139) to maximum Life\n+42% to Fire Resistance"):
    picker.chosen, a.clipboard_get = [], lambda: text; picker._paste_stats(); check({f.label() for f, _v in picker.chosen} == {"+# to maximum Life", "+#% to Fire Resistance"}, ("Paste stats", text, [f.label() for f, _v in picker.chosen]))
    a.vars["g_class"].set("Rings"); a.g_status, a.guide_set = Lbl(), mock.MagicMock(); a._g_paste_item(); check([r[0].label() for r in a.guide_set.call_args.args[1]] == ["+# to maximum Life", "+#% to Fire Resistance"], ("the planner's button", a.g_status.kw))
# a report has the item as the game wrote it: only that shows what the app read wrong
a.check_text(a._tr(KOREAN[4])); m.webbrowser = mock.MagicMock()
with mock.patch("webbrowser.open"): a.report_problem()
check("냉기 피해 10(8-12)% 증가" in put[-1] and "game_lang = 한국어" in put[-1], put[-1][-900:])
# a real Korean waystone lights up for what the page made, and a run with the page's own text ends at it
check(RX.Search(a._rx_entry_text(way)[0]).matches(KOREAN[1]) and not RX.Search(a._rx_entry_text(way)[0]).matches(KOREAN[0]), "감전")
a.rxg["wr"].pick_saved("nothing"); a.vars["wr_goal"].set("regex"); a.vars["wr_rx"].set(a._rx_entry_text(way)[0]); goal = a.rxg["wr"].goal()
check(goal.hits(KOREAN[1]) and not goal.hits(KOREAN[0]), "My regex with the page's text")
# My regex: the player's own text in his game's language is recognized, with the odds and the cost its English twin has in an English game
card, WIDE = a.rxg["chaos"], '"냉기 피해 (1[0-2]|\\d{3,})\\(" "^시전 속도"'
def reads(text, cls="Jewels"):
    a.vars["chaos_goal"].set("regex"); a.vars["chaos_rx_cls"].set(cls); a.vars["chaos_rx_base"].set(""); card.item = None; card.set_text(text); card.refresh(now=True)
    return card.status, [(x["mark"], x["tiers"], x["side"], x["chance"]) for x in card.shown]
game("English"); twin = reads('"(1[0-2]|\\d{3,})\\(.*increased cold damage" "increased cast speed"'); lost = reads(WIDE)
check(twin[0] == "exact" and [x[0] for x in twin[1]] == ["ok", "ok"] and all(x[3].startswith("1 in ") for x in twin[1]) and lost[0] == "none" and card.shown[0]["text"].endswith("isn't recognized"), (twin, lost))
game("한국어"); check(reads(WIDE) == twin and "Chaos" in card.cost and "increased Cold Damage" in card.shown[0]["text"], ("the Korean text in a Korean game", twin, reads(WIDE), card.cost, [x["text"] for x in card.shown]))
back = reads('"increased cold damage"'); check(back[0] == "none" and "isn't recognized in 한국어" in card.shown[0]["text"], ("an English text there finds nothing, and the card says so", back, card.shown))
again = []; real_refresh, card.refresh = card.refresh, lambda *x, **k: again.append(1); game("Deutsch"); game("한국어"); card.refresh = real_refresh; check(len(again) == 2, "another language: the card is worked out again")
JEWEL = a._tr(KOREAN[4].replace("\n", "\r\n")); a._poll()
def refused(text): card.set_text(text); a.__dict__.pop("_rx_ok", None); return a._rx_refused(card.goal(), JEWEL)
check(refused(WIDE) is None and refused('"카오스 피해"') is None, ("nothing to ask about before a run", refused('"카오스 피해"')))
no = refused('"increased chaos damage"'); check(no[0] == "CHECK THE REGEX" and "Your game is in 한국어" in no[2], no)
no = refused('"화염 피해"'); check(no[0] == "CHECK THE REGEX" and "can't roll on Sapphire" in no[2] and "Your game" not in no[2], ("a stat of another jewel", no))
check(refused('"!사파이어" "카오스 피해"')[0] == "CAN'T MATCH" and refused('"없는 말"')[0] == "CHECK THE REGEX", "what stays on the item, and words nothing has")
check(card.goal().hits(KOREAN[4]) == [] and refused('"냉기 피해"') is None and card.goal().hits(KOREAN[4]), "a run looks at the game's own text")
a.after = lambda ms, go=None, *x: go() if ms == 400 else None; keep = a.bn_keep; keep.note = Lbl()
keep.set_text('"iron rune$"'); check("doesn't know \"iron rune$\" in 한국어" in keep.note.cget("text"), ("the bench would keep nothing back", keep.note.kw))
keep.set_text('"%s"' % ko_name("Iron Rune")); check(keep.note.cget("text") == "", keep.note.kw)
game("English"); keep.set_text('"iron rune$"'); check(keep.note.cget("text") == "", keep.note.kw); keep.set_text(""); game("한국어"); a.after = lambda *x, **k: None
# the scanner's and the sweep's keepers: by the names the game has there, letter by letter
rows = [{"keep": True, "name": n, "t1": 1, "t2": 0} for n in ("찬란한 지혜", "Mächtiger Topasring", "Doom Loop")]
check(TL.keeper_searches(rows, 250) == [('"찬란한 지혜|Mächtiger Topasring|doom loop"', 3)], TL.keeper_searches(rows, 250))
# the file with the words is gone: no text at all, and the page says why
real_native, a._natives = m.SE.native, {}
m.SE.native = lambda *x, **k: None
a._rx_update(); a._vaal_refresh(); put.clear(); h._light()
for name, text, note in (("Search regex", a.rx_out.get(), a.rx_note.cget("text")), ("Vaal", a.vl_rx.get(), a.vl_rx_note.cget("text")), ("live helper", "".join(put), h.verdict.cget("text")), ("saved", a.rx_saved_text("Cold"), a.rx_note.cget("text"))):
    check(text == "" and "한국어" in note and "download the app again" in note, (name, text, note))
m.SE.native, a._natives = real_native, {}
print(ok, "checks passed")
