# v0.11 pages with stubbed tkinter: sidebar, prices, sales, chat keys, map tracker, best route, profit finder.
import re, os
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
import poe2_affixes as AX, poe2_clientlog as LG
a = m.App()
a.clog.enabled = False
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1
# sidebar: every page is listed in a known section, in build order
names = [a.tabs.tab(i, "text") for i in range(a.tabs.index("end"))]
check(names[0] == "Home" and names[1:9] == ["Chaos spam", "Transmute & Augment", "Craft planner", "Custom route", "Search regex",
                    "Waystone roller", "Forgemaster's Bench", "Stash scanner"], names)
for gone in ("Profit finder", "Craft queue", "Stash tools"):
    check(gone not in names and gone not in m.NAV_PAGES, f"{gone} removed (2026-12-20)")
for n in names:
    check(n in m.NAV_PAGES, f"{n} has a section")
check(names[a.check_tab_index] == "Item check", "check tab index")
for want in ("Prices", "Net worth", "Sales", "Map tracker", "Hotkeys", "Settings"):
    check(want in names, want)
# price lines
a.book.cpd, a.book.epc, a.book.when = 25.0, 6.0, 1.0
a.vars["chaos_per_div"].set("25"); a.vars["ex_per_chaos"].set("6")      # what _sync_prices does with a book just fetched
t, h, c, l = a._mk_lines({"kind": "exchange", "name": "Chaos Orb", "each_div": 0.04, "stack": 20, "total_div": 0.8})
check(h == "120 Ex" and "Stack of 20" in l[0], (h, l))
t, h, c, l = a._mk_lines({"kind": "unique", "name": "Bushwhack", "floor": {"min": 10, "low": 12, "median": 15, "n": 9},
                           "floor_total": 72, "like": {"min": 50, "low": 75, "median": 80, "n": 5}, "like_total": 6,
                           "used": ["x"], "roll": 0.71})
check(h == "≈ 3.0 Div" and "72 listed" in l[0] and "71%" in l[2], (h, l))
t, h, c, l = a._mk_lines({"kind": "rare", "need": 2, "of": 3, "total": 40, "confidence": "fair",
                           "summary": {"min": 25, "low": 30, "median": 60, "n": 9}})
check(h == "1.2 Div – 2.4 Div" and "2 of its 3" in l[0] and c == m.ACCENT, (h, l))
check("From 9 sellers" in l[0], ("a price says how many sellers it comes from", l))
check("9 sellers" in a._mk_lines({"kind": "unique", "name": "B", "floor": {"min": 10, "low": 12, "median": 15, "n": 9},
                                   "floor_total": 72, "like": None, "like_total": 0, "used": []})[3][0], "unique: sellers")
t, h, c, l = a._mk_lines({"kind": "rare", "need": 3, "of": 3, "total": 2, "confidence": "few",
                           "summary": {"min": 25, "low": 30, "median": 30, "n": 2}})
check(c == m.ORANGE and h.startswith("≈") and "Only 2 sellers" in l[0] and "not a market price yet" in l[0], (h, c, l))
t, h, c, l = a._mk_lines({"kind": "rare", "need": 3, "of": 3, "total": 1, "confidence": "few",
                           "summary": {"min": 25, "low": 25, "median": 25, "n": 1}})
check("Only 1 seller " in l[0], l)
t, h, c, l = a._mk_lines({"kind": "rare", "need": 2, "of": 3, "total": 40, "confidence": "good", "fixed": True,
                           "summary": {"min": 25, "low": 30, "median": 60, "n": 10}})
check(any(x.startswith("⚠") and "price-fixed" in x for x in l[:4]), ("price-fixing warning in the first 4 lines", l))
t, h, c, l = a._mk_lines({"kind": "unique", "name": "B", "floor": {"min": 10, "low": 12, "median": 15, "n": 2},
                           "floor_total": 2, "like": None, "like_total": 0, "used": [], "fixed": True})
check(c == m.ORANGE and any("Only 2 sellers" in x for x in l) and any(x.startswith("⚠") for x in l[:4]), (c, l))
uni_ = lambda **k: a._mk_lines(dict({"kind": "unique", "name": "B", "floor": None, "floor_total": 0, "like": None, "like_total": 0, "used": ["x"], "fixed": False}, **k))
check(uni_()[1:] == ("Not listed", "#e0a050", ["Nobody is selling one right now."]) and uni_(floor_total=7)[1:] == ("No price", "#e0a050", ["7 are listed, but at no price that can be read."]), (uni_(), uni_(floor_total=7)))
floor_ = {"min": 10, "low": 12, "median": 15, "n": 9}
check("None listed with rolls as good as yours." in uni_(floor=floor_)[3] and "3 with rolls as good as yours, but at no price that can be read." in uni_(floor=floor_, like_total=3)[3], uni_(floor=floor_, like_total=3))
# the planner's market check names sellers too
a._pl_market_show("L", "Vile Robe", 30, {"low": 5.0, "min": 4.0, "n": 2}, 12, {"low": 50.0, "min": 40.0, "n": 9}, [],
                  fixed=True)
txt = a.pl_market_lbl.config.call_args_list[-1][1]["text"]
check("2 sellers" in txt and "9 sellers" in txt and "price-fixed" in txt, txt)
check("2 sellers; only" not in txt and "only 2 sellers" in txt, ("said once", txt))
# a price from 1-2 sellers, or a price-fixed page, isn't filled into Base price / Sells for (it would set the profit)
a.vars["pl_base_price"].set(""); a.vars["pl_sell_price"].set("")
a._pl_market_show("L", "Vile Robe", 30, {"low": 5.0, "min": 4.0, "n": 2}, 12, {"low": 50.0, "min": 40.0, "n": 9}, [],
                  fixed=True)
txt = a.pl_market_lbl.config.call_args_list[-1][1]["text"]; fg = a.pl_market_lbl.config.call_args_list[-1][1]["fg"]
check(a.vars["pl_base_price"].get() == "" and a.vars["pl_sell_price"].get() == "" and "not filled in" in txt.lower()
      and fg == m.ORANGE, (txt, fg, a.vars["pl_sell_price"].get()))
a._pl_market_show("L", "Vile Robe", 30, {"low": 0.0299, "min": 0.0299, "n": 10}, 12, {"low": 0.4, "min": 0.25, "n": 9}, [])
said_ = str(a.pl_market_lbl.config.call_args[1].get("text")); check("0.03 Chaos (cheapest 0.03, 10 sellers)" in said_ and "0.4 Chaos (cheapest 0.25, 9 sellers)" in said_ and "0.0 " not in said_, ("1 Exalted Orb isn't 0 Chaos", said_))
a._pl_market_show("L", "Vile Robe", 30, None, 0, None, [])
said_ = str(a.pl_market_lbl.config.call_args[1].get("text")); check("no price that can be read, 30 listed" in said_ and "Finished item: nobody sells it" in said_, said_)
a._pl_market_show("L", "Vile Robe", 30, {"low": 5.0, "min": 4.0, "n": 6}, 12, {"low": 50.0, "min": 40.0, "n": 9}, [])
check(a.vars["pl_base_price"].get() == "5" and a.vars["pl_sell_price"].get() == "50", "enough sellers: filled in")
# held back: an old Sells for is cleared (it would still set the profit); a base price is kept and named
a.vars["pl_base_price"].set("7"); a.vars["pl_sell_price"].set("500")
a._pl_market_show("L", "Vile Robe", 30, {"low": 5.0, "min": 4.0, "n": 1}, 12, {"low": 80.0, "min": 80.0, "n": 1}, [])
txt = a.pl_market_lbl.config.call_args_list[-1][1]["text"]
check(a.vars["pl_sell_price"].get() == "" and a.vars["pl_base_price"].get() == "7" and "7 from before" in txt, txt)
# Check market from the click to the text, with the trade site replaced: any 2 of 3 stats that share a line, all of them, and a stat the site can't search for. Then nobody can say what the finished
# item costs: it used to look for one without that stat, and filled in its price ("Sells for")
import poe2_trade as TR
class Now:                                                             # a thread that runs at once
    def __init__(self, target, daemon=None): self.start = target
class Shop:
    asked, answers = [], {}
    def __init__(self, *x, **k): pass
    def prices(self, q, league, n=10):
        plain = q["query"]["filters"]["type_filters"]["filters"]["rarity"]["option"] == "normal"; self.asked.append("base" if plain else q)
        if not plain and self.answers.get("no"): raise self.answers["no"]
        return 40, [{"amount": 5 if plain else 50, "currency": "chaos"}] * 9
before = m.threading.Thread, m.TR.TradeClient, m.TR.load_stats, a.after, a.pl_simulate, a.targets, TR.MOST
known = ["#% increased Energy Shield", "# to maximum Energy Shield (Local)", "# to maximum Life", "# to Spirit"]
m.threading.Thread, m.TR.TradeClient, a.after, a.pl_simulate = Now, Shop, lambda ms, f=None, *x: f(*x) if f else None, lambda: None
m.TR.load_stats = lambda path, fetch=True: {"entries": [{"id": f"explicit.{i}", "text": t, "type": "explicit"} for i, t in enumerate(known)]}
a.vars["league_manual"].set(True); a.vars["item_class"].set("Body Armours"); a.vars["est_variant"].set("Vile Robe"); a.vars["chaos_per_div"].set("25"); a.vars["ex_per_chaos"].set("6")
def market(need, *families, sell="500"):
    a.targets = [AX.Target(next(f for (_side, name), f in a.affixes.classes["Body Armours"].items() if name == w), ("T1", "T2")) for w in families]
    Shop.asked.clear(); a.vars["need"].set(need); a.vars["pl_sell_price"].set(sell); a._pl_market(); return list(Shop.asked), a.pl_market_lbl.config.call_args_list[-1][1]["text"], a.vars["pl_sell_price"].get()
PURE, HYBRID, FLAT_ = "LocalEnergyShieldPercent", "LocalIncreasedEnergyShieldAndLife", "LocalEnergyShield"
asked, txt, sell = market(2, PURE, HYBRID, FLAT_)
check(len(asked) == 2 and asked[0] == "base" and len(asked[1]["query"]["stats"]) > 1 and all(g["type"] == "count" for g in asked[1]["query"]["stats"]) and sell == "50" and "Not searchable" not in txt, (asked, txt, sell))
asked, txt, sell = market(3, PURE, HYBRID, FLAT_)
check(len(asked) == 2 and [g["type"] for g in asked[1]["query"]["stats"]] == ["and"] and len(asked[1]["query"]["stats"][0]["filters"]) == 3 and sell == "50", (asked, txt, sell))
known[1] = "# to something else"                                      # the site has no flat energy shield now
asked, txt, sell = market(3, PURE, HYBRID, FLAT_)
check(asked == ["base"] and sell == "" and "Finished item: unknown" in txt and "maximum Energy Shield" in txt and "nobody sells" not in txt and "set the price" not in txt and "Base price" in txt, ("one of three isn't known there", asked, txt, sell))
check(a.pl_market_lbl.config.call_args_list[-1][1]["fg"] == m.ORANGE, "and it doesn't look like a good answer")
asked, txt, sell = market(2, PURE, HYBRID, FLAT_)
check(len(asked) == 2 and sell == "50" and "Not searchable: +" in txt and "Finished item: 50" in txt, ("two of them are: those two, and what it left out", asked, txt, sell))
# and of a two-line stat it knows only the life now: with that alone, anything with some life would be "the finished item", and cheap
known[0] = "# to something else"; asked, txt, sell = market(1, HYBRID); known[0] = "#% increased Energy Shield"
check(asked == ["base"] and sell == "" and "Finished item: unknown" in txt and "increased Energy Shield" in txt, ("half of the stat isn't known there", asked, txt, sell))
known[1] = "# to maximum Energy Shield (Local)"
# too large for somebody without a login: said, and the next click asks a smaller question
Shop.answers["no"] = TR.TooComplex("Query is too complex."); most = TR.MOST
asked, txt, sell = market(2, PURE, HYBRID, FLAT_); check("too complex" in txt and "again" in txt and TR.MOST == TR.SMALLER < most, (txt, TR.MOST))
asked, txt, sell = market(2, PURE, HYBRID, FLAT_); check("too complex" in txt and "fewer stats" in txt and "again" not in txt and TR.MOST == TR.SMALLER, (txt, TR.MOST))
Shop.answers.clear()
# a Time-Lost jewel has the same stats with other numbers: 1-2% Accuracy where the ordinary one has 5-10%. It was asked for with the ordinary one's: "nobody sells it. You'd set the price."
known.append("#% increased Accuracy Rating"); jewel, f_ = next((b, f) for b in a.pool.data["Jewels"] if b.startswith("Time-Lost") for f in a.affixes.classes["Jewels"].values() if f.family in ("IncreasedAccuracyPercent", "AccuracyPercent", "IncreasedAccuracy") and a._g_fam("Jewels", b, f.affix, f.family))
a.vars["item_class"].set("Jewels"); own_ = a._g_fam("Jewels", jewel, f_.affix, f_.family)
for base_ in (jewel, next(b for b in a.pool.data["Jewels"] if not b.startswith("Time-Lost"))):
    a.vars["est_variant"].set(base_); a.targets = [AX.Target(f_, ("T1",))]; a.vars["need"].set(1); Shop.asked.clear(); a._pl_market(); least = Shop.asked[1]["query"]["stats"][0]["filters"][0]["value"]["min"]
    rolls = [tuple(map(int, re.search(r"\((\d+)-(\d+)\)", a.extra.names[t[0]][1]).groups())) for t in a._g_fam("Jewels", base_, f_.affix, f_.family).tiers]
    check(any(lo <= least <= hi for lo, hi in rolls), ("a number this jewel can have", base_, least, rolls))
a.vars["item_class"].set("Body Armours"); a.vars["est_variant"].set("Vile Robe")
m.threading.Thread, m.TR.TradeClient, m.TR.load_stats, a.after, a.pl_simulate, a.targets, TR.MOST = before
# 3 sellers, every stat matching: rough because of few sellers, not "several stats differ"
t, h, c, l = a._mk_lines({"kind": "rare", "need": 3, "of": 3, "total": 3, "confidence": "rough",
                           "summary": {"min": 25, "low": 30, "median": 30, "n": 3}})
check("several stats differ" not in l[0] and "3 sellers" in l[0], l)
# listed, but every seller uses a currency without a price here: say so, and keep the price-fixing warning
t, h, c, l = a._mk_lines({"kind": "rare", "need": 3, "of": 3, "total": 40, "confidence": "rough", "summary": None,
                           "fixed": True})
check("No similar items listed" not in h + " ".join(l) and any(x.startswith("⚠") for x in l), (h, l))
check(a._mk_lines({"kind": "none"})[1] == "No market price", "none")
# sales + chat lines
a.vars["sale_alert"].set(False)
I = "2026/12/17 06:40:43 3360671 2caa05ff [INFO Client 2448] "
ev = LG.parse_line(I + '@From Buyer_One: Hi, I would like to buy your Golem Nail, Emerald Ring listed for 1 divine in Conquerors of Wraeclast (stash tab "~price"; position: left 3, top 5)')
a._log_event(ev)
check(a.sales and a.sales[0]["who"] == "Buyer_One" and a.sales[0]["price"] == "1 divine", "sale added")
a.sl_tree.selection.return_value = ()
check(a._chat_lines("invite") == ["/invite Buyer_One"], a._chat_lines("invite"))
check(a._chat_lines("thanks") == ["@Buyer_One Thanks!"], "thanks: one whisper, no kick (one action per key)")
check("quicksell" not in [x[0] for x in a.HK_ACTIONS], "quick sell key removed")
check(a._chat_lines("hideout") == ["/hideout"] and a._chat_lines("exit") == ["/exit"], "plain commands")
a.vars["hk_custom_text"].set("/itemfilter"); check(a._chat_lines("custom") == ["/itemfilter"], "custom line")
# hotkeys: clashes and program keys refused
a.vars["hk_hideout"].set("f2"); a.vars["hk_exit"].set("f2"); a.vars["hk_trade"].set("f9")
a._hk_apply()
check(a.chat_keys == {"f2": "hideout", "f11": "odds"}, a.chat_keys)
a.q.queue.clear() if hasattr(a.q, "queue") else None
class K: name = "f2"
a._on_key(K())
check(a.q.get_nowait() == ("chat_key", "hideout"), "chat key queued")
# map tracker through the app's log events
area = lambda name, seed: LG.parse_line(f'2026/12/17 06:40:43 1 x [DEBUG Client 1] Generating level 79 area "{name}" with seed {seed}')
a._log_event(area("MapEpitaph", "11"))
check(a.maps.cur and a.maps.cur["name"] == "Epitaph", "map started")
a._log_event(LG.parse_line(I + ": Me has been slain."))
check(a.maps.cur["deaths"] == 1, "death counted")
# the game's log: looked for off the window's thread, both names of the file (Client.txt, Kakao's KakaoClient.txt) in what the page says and in its dialog
import tempfile, time
def told(seconds=5, want=lambda: True):
    end = time.time() + seconds
    while time.time() < end:
        a._poll()
        if want(): return a.sl_path.config.call_args.kwargs["text"]
        time.sleep(.02)
    return a.sl_path.config.call_args.kwargs["text"]
a.sl_path, a.after = mock.MagicMock(), lambda *x: None
folder = tempfile.mkdtemp(); log = os.path.join(folder, "logs", "KakaoClient.txt"); os.makedirs(os.path.dirname(log)); open(log, "w").close()
here, asked = [None], []
def find(own):
    asked.append((own, threading.current_thread() is threading.main_thread())); return here[0] or ""
import threading
LG.find_log, real_find = find, LG.find_log
a._log_thread = None; a.vars["log_watch"].set(True); a.vars["client_log"].set("")
a._log_start(); text = told(want=lambda: a.sl_path.config.called and a._log_thread is None)
check(asked == [("", False)] and "Client.txt" in text and "KakaoClient.txt" in text and "Browse" in text and a._log_thread is None, ("not found: which file to choose, and it can be tried again", asked, text))
# ... and the Map tracker says why it stays empty (Steam on another drive, 25 Dec 2026: "Not in a map" without a reason), with a button to choose the log
a.mp_now, a.mp_now_sub, a.mp_log_btn = mock.MagicMock(), mock.MagicMock(), mock.MagicMock()
says = lambda: (a._mp_tick(once=True), a.mp_now.config.call_args.kwargs["text"], a.mp_now_sub.config.call_args.kwargs["text"], a.mp_log_btn.mock_calls[-1][0])[1:]
a.maps.cur = None
title, line, button = says()
check("wasn't found" in title and "KakaoClient.txt" in line and "Client.txt" in line and button == "grid", ("no log: it says so, and where it can be chosen", title, line, button))
a.vars["log_watch"].set(False); title, line, button = says(); a.vars["log_watch"].set(True)
check("Sales" in line and "Follow the game's log" in line and button == "grid_remove", ("switched off: it says where", title, line, button))
here[0] = log
a._log_start(); check(told(want=lambda: a.sl_path.config.call_args.kwargs["text"] == log) == log, "found: its place is shown")
a.maps.cur = None
with open(log, "a", encoding="utf-8") as f: f.write('2026/12/26 11:08:12 1 x [DEBUG Client 1] Generating level 79 area "MapWillow" with seed 7\n')
told(want=lambda: a.maps.cur); check(a.maps.cur and a.maps.cur["name"] == "Willow", "and it is followed")
a.maps.cur = None; check(says() == ("Not in a map", "Open a map and it starts by itself.", "grid_remove"), ("a log and no map: as before", says()))
a._log_thread = None; LG.find_log = real_find
picked = {}
fd = types.ModuleType("tkinter.filedialog"); fd.askopenfilename = lambda **k: (picked.update(k), "")[1]
tk.filedialog = sys.modules["tkinter.filedialog"] = fd
a._log_browse()
check(set(picked["filetypes"][0][1]) == {"Client.txt", "KakaoClient.txt"} and "KakaoClient.txt" in picked["title"], ("the dialog shows both without another file type", picked))
# best route on real data
cls = "Boots"
fams = a.affixes.families(cls)
t1 = [AX.Target(f, ("T1",)) for f in fams if "Movement Speed" in f.label()][:1]
a.set_targets(cls, t1, a.pool.best_variant(cls, t1), None)
cls_, base, pool = a._pl_base_pool()
r = a._pl_eval(pool, t1, 1, 82, None, [{"kind": "Transmutation"}, {"kind": "Augmentation"}], 300, None, 0.0)
check(0 < r["p"] < 1 and r["finished_div"] is None or r["finished_div"] >= 0, r)
rows = [("A", [{"kind": "Transmutation"}], {"p": 0.5, "finished_div": 2.0, "missing": set()}),
        ("B", [{"kind": "Regal"}], {"p": 0.2, "finished_div": 1.0, "missing": {"x"}}),
        ("C", [{"kind": "Chaos"}], {"p": 0.0, "finished_div": None, "missing": set()})]
a.pl_best_tree.get_children.return_value = ("i1",)
a._pl_best_show(rows)
order = [c.kwargs["values"][0] if c.kwargs else c.args[2]["values"][0] for c in a.pl_best_tree.insert.call_args_list[-3:]]
check(order == ["A", "B", "C"], (order, "B costs less only because a price is missing"))
# auto-calibration on the owner's screen size: measured values come back exactly
a.cal_screen = (3440, 1440)
a.vars["calib_ui"].set(100); a.vars["est_chaos_tier"].set("Orb"); a.vars["ta_trans_tier"].set("Greater")
a.calibrate_all()
check((a._num("inventory_x1"), a._num("inventory_y1"), a._num("quad_x2"), a._num("quad_y2")) == (2613, 819, 845, 992), "grids")
check((a._num("orb_x"), a._num("orb_y")) == (87, 598) and (a._num("ta_trans_x"), a._num("ta_trans_y")) == (167, 243), "orbs")
a.cal_screen = (1920, 1080)
a.calibrate_all()
check((a._num("inventory_x1"), a._num("inventory_y1")) == (1300, 614), "1080p inventory")
# the Orb of Alchemy lies in a slot of its own, too (measured 26 Dec 2026), so nothing is left to pick for the Waystone roller
check((a._num("wr_alch_x"), a._num("wr_alch_y")) == (267, 180) and "Alchemy" not in a.cal_note.config.call_args.kwargs["text"], (a._num("wr_alch_x"), a.cal_note.config.call_args))
a.cal_screen = (3440, 1440); a.vars["est_chaos_tier"].set("Perfect"); a.calibrate_all()
check((a._num("wr_alch_x"), a._num("wr_alch_y")) == (356, 240) and (a._num("orb_x"), a._num("orb_y")) == (247, 598), "the Perfect column is measured")
check("Show positions" not in a.cal_note.config.call_args.kwargs["text"] and "Not known" not in a.cal_note.config.call_args.kwargs["text"], a.cal_note.config.call_args)
a.vars["est_chaos_tier"].set("Orb")
# the slots at the bottom of the tab take anything: what lay there on the PC it was measured on lies somewhere else for everybody else. A player's own pick stays
import json, poe2_calib as CB
check(not [n for n in ("omen of the sovereign", "verisium", "breach splinter", "sanguar resin", "sanguar thread") if CB.currency_slot(n, 3440, 1440)], "only slots that belong to one currency")
old_steps = getattr(a, "pl_steps", []); a.pl_steps = [{"kind": "Annulment", "tier": "Orb"}, {"kind": "Exalted", "tier": "Greater", "omen": "Omen of the Sovereign"}]
omen_ = [n for n, what in __import__("poe2_tools").run_slots(a.pl_steps) if "omen" in what]
a.vars["pl_pos"].set(json.dumps({n: [2700, 900] for n in omen_})); a.calibrate_all(); pos_ = json.loads(a.vars["pl_pos"].get())
check(omen_ and pos_[omen_[0]] == [2700, 900] and pos_["Orb of Annulment"] == [536, 240] and pos_["Greater Exalted Orb"] == [167, 510], pos_)
a.pl_steps = old_steps; a.vars["pl_pos"].set("{}")
# fracturing
import poe2_tools as TL
check(TL.can_use({"kind": "Fracturing"}, {"rarity": "rare", "prefix": 2, "suffix": 2, "free_prefix": 2, "free_suffix": 2})[0], "fracture ok")
check(not TL.can_use({"kind": "Fracturing"}, {"rarity": "rare", "prefix": 1, "suffix": 2, "free_prefix": 1, "free_suffix": 2})[0], "fracture needs 4 mods")
# loot filter
import tempfile, poe2_filter as FL
d = tempfile.mkdtemp()
open(os.path.join(d, "Mine.filter"), "w").write("Show\n    Rarity Unique\n")
pth = FL.write("Mine", {"Luxurious Slippers", "Sapphire Ring"}, 80, d)
txt = open(pth).read()
check(pth.endswith("Mine + RollsOfExile.filter") and 'BaseType == "Luxurious Slippers" "Sapphire Ring"' in txt
      and txt.index("ItemLevel >= 80") < txt.index("Rarity Unique"), "filter block first")
FL.write("Mine", {"Sapphire Ring"}, 70, d)
check(open(pth).read().count(FL.MARK_START) == 1 and FL.list_filters(d) == ["Mine"], "rewrites, original kept")
check(open(os.path.join(d, "Mine.filter")).read() == "Show\n    Rarity Unique\n", "original untouched")
# build import
import poe2_build as BD
XML = """<PathOfBuilding2><Build level="92" className="Witch" ascendClassName="Lich"><PlayerStat stat="Life" value="2100"/>
<PlayerStat stat="FireResist" value="75"/></Build><Items activeItemSet="1"><Item id="1">Rarity: RARE
Gloom Tread
Luxurious Slippers
Item Level: 80
Implicits: 0
{tags:life}+60 to maximum Life
{range:0.5}+30% to Fire Resistance
20% increased Movement Speed</Item><ItemSet id="1"><Slot name="Boots" itemId="1"/></ItemSet></Items></PathOfBuilding2>"""
code = BD.encode(XML)
b = BD.Build(code)
check(b.level == 92 and b.cls == "Lich" and b.stats["Life"] == 2100 and "Boots" in b.slots, "build parsed")
check(BD.mod_lines(b.slots["Boots"]) == ["+60 to maximum Life", "+30% to Fire Resistance", "20% increased Movement Speed"], "pob mod lines")
rows = BD.compare(["+80 to maximum Life", "25(15-25)% increased Movement Speed"], BD.mod_lines(b.slots["Boots"]))
d = {r[0]: r[3] for r in rows}
check(d["# to maximum Life"] == 20 and d["#% increased Movement Speed"] == 5 and d["#% to Fire Resistance"] == -30, d)
a._bd_load(code)
check(a.build and a.vars["build_code"].get() == code, "app loads build")
BOOT = "Item Class: Boots\r\nRarity: Rare\r\nX\r\nLuxurious Slippers\r\n--------\r\nItem Level: 80\r\n--------\r\n+80 to maximum Life\r\n"
a.check_text(BOOT)
vt = a.vs_title.config.call_args_list[-1][1]["text"]
check("Against your Boots" in vt and "1 better" in vt, vt)
# languages: the reading itself is in tests/smoke_lang.py
import poe2_lang as LN
FR = "Classe d'objet: Bottes\nRareté: Rare\nPas Sombres\nSouliers inconnus\n--------\nNiveau de l'objet: 80\n--------\n+60 de Vie maximale\n+30% à la Résistance au feu"
a.check_text(a._tr(FR))
check("Rarity: Rare" in a.chk_text and "Item Level: 80" in a.chk_text and "+60 to maximum Life" in a.chk_text and "+30% to Fire Resistance" in a.chk_text and "Pas Sombres" in a.chk_text, a.chk_text)
a._lang_teach("Bottes", "Boots")                   # an item type the lists don't have: the player says it once
check(a._lang_learned() == {"Bottes": "Boots"} and "Item Class: Boots" in a.chk_text and "Item Class: Boots" in a._tr(FR), a.chk_text[:40])
# which language is a copied item in? The words are the game's (the same in every copied item: second line)
for lang, first, second in (("English", "Item Class: Boots", "Rarity: Rare"), ("Русский", "Класс предмета: Сапоги", "Редкость: Редкий"),
                            ("Français", "Classe d'objet: Bottes", "Rareté: Rare"), ("Deutsch", "Gegenstandsklasse: Stiefel", "Seltenheit: Selten"),
                            ("Español", "Clase de objeto: Botas", "Rareza: Raro"), ("Português", "Classe do Item: Botas", "Raridade: Raro"),
                            ("日本語", "アイテムクラス: 靴", "レアリティ: レア"), ("한국어", "아이템 종류: 장화", "아이템 희귀도: 희귀"),
                            ("繁體中文", "物品種類: 鞋子", "稀有度: 稀有"), ("ไทย", "ชนิดไอเทม: รองเท้า", "ความหายาก: แรร์")):
    for nl in ("\n", "\r\n"):
        item = nl.join((first, second, "X", "Y", "--------", "Z: 80"))
        check(LN.item_language(item) == lang, (lang, LN.item_language(item)))
        check(LN.item_language(nl.join(("You cannot use this item. Its stats will be ignored", "--------", item))) == lang, ("a line above it", lang))
check(LN.item_language("Ein Gegenstand: X\nQualität: Y\nX\n--------\nZ") == "", "no item we know")
for t in ("", None, "hello", "Rarity", "poe2roller-wait-1", "\"Item Rarity: +45%\"", "--------"):
    check(LN.item_language(t) == "", t)
# a run with the game in another language: it can't tell a hit there, so it says why it doesn't start (it said "Check the Item position")
import poe2_roller as _m
copied = {}
_paste, _copy, _send = _m.pyperclip.paste, _m.pyperclip.copy, _m.send_copy
_m.pyperclip.paste, _m.pyperclip.copy = lambda: copied["t"], lambda t: copied.update(t=t)
try:
    LN._made["Русский"] = None                      # its word list isn't there: it says so
    for item, words in (("Класс предмета: Амулеты\r\nРедкость: Редкий\r\nX\r\nY\r\n--------\r\n+3", ("Русский", "missing")), ("", ("Check the Item position",))):
        _m.send_copy = lambda *h: item and copied.update(t=item)
        cfg = dict(item_x=1, item_y=2, copy_ms=0, action_ms=0, verify_ms=0, need=1, dry_run=False)
        check(a._copy_item(cfg) == "" and all(w in a._cant_read() for w in words), (item[:20], a._cant_read()))
    _m.send_copy = lambda *h: copied.update(t="Item Class: Boots\nRarity: Rare\nX\nY\n--------\n")
    check(a._copy_item(cfg).startswith("Item Class: Boots") and "language" not in a._cant_read(), "English again: nothing left of the warning")
finally:
    _m.pyperclip.paste, _m.pyperclip.copy, _m.send_copy = _paste, _copy, _send
print(f"{ok} checks passed")
