# Safe: the stash sweep. The player copies the items of a tab one by one; the app remembers them, marks the keepers and those worth
# crafting on, and gives the stash search that lights them up. Also: asking the market about the best ones. Run: python tests/smoke_sweep.py
import os, time, queue as _queue
os.environ["POE2ROLLER_EDITION"] = "safe"
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
import poe2_tools as TL, poe2_affixes as AX
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1

# ---------------------------------------------------------------- the search text: more keepers than one search holds
rows = [{"keep": True, "name": f"Doom Loop {i}", "t1": 9 - i, "t2": 0} for i in range(9)] + [{"keep": False, "name": "Junk", "t1": 0, "t2": 0}]
parts = TL.keeper_searches(rows, 61)
check(len(parts) == 2 and [n for _t, n in parts] == [5, 4], parts)
check(all(len(t) <= 61 and t.startswith('"') and t.endswith('"') for t, _n in parts) and "junk" not in parts[0][0] + parts[1][0], parts)
check(parts[0][0].startswith('"doom loop 0|doom loop 1') and TL.keeper_search(rows, 61) == (parts[0][0], 5, 9), "the best ones first, as before")
check(TL.keeper_searches([], 250) == [] and TL.keeper_searches([dict(rows[0], name="x" * 80)] + rows[1:3], 61)[0][1] == 2, "a name too long for the box is left out")
check(TL.keeper_searches([rows[0], dict(rows[0])], 250) == [('"doom loop 0"', 2)], "two with the same name: one word lights up both")

# ---------------------------------------------------------------- worth crafting on: the few best, best first
def r(name, level, wants, room=2):
    return {"name": name, "level": level, "wants": wants, "room": room, "keep": False, "t1": 0, "t2": 0}
picks = TL.craft_picks([r("a", "maybe", [1]), r("b", "look", [1, 2]), r("c", "no", []), r("d", "look", [1, 1, 2]), r("e", "full", [1, 1, 1], 0), r("f", "look", [1, 1])], 3)
check([p["name"] for p in picks] == ["d", "f", "b"], [p["name"] for p in picks])
check([p["name"] for p in TL.craft_picks([r("a", "maybe", [2]), r("b", "maybe", [1]), r("c", "", [])], 5)] == ["b", "a"], "maybes only when nothing is better")
check(TL.craft_picks([r("a", "look", [1, 1]), r("b", "maybe", [1])], 5)[1]["name"] == "b" and TL.craft_picks([], 5) == [], "then the maybes")

# ---------------------------------------------------------------- the app
a = m.App()
a.clog.enabled = False
a._save_config = lambda *x, **k: None
# a mod that only has one tier is no "T1": the game writes "Tier: 1" on all of a jewel, a tablet and a waystone, and until 0.23.0 every rare one was a keeper
REAL = [x.strip("\n") for x in open(os.path.join(os.path.dirname(__file__), "real_items.txt"), encoding="utf-8").read().replace("\r", "").split("\n=====\n")]
kinds = {}
for text_ in REAL:
    res_ = AX.analyze_item(text_, a.affixes, a.pool, a.extra); row_ = TL.scan_row(res_); better = [x for x in res_["mods"] if x["tier"] == 1 and x["tiers"] != 1]
    check(row_["t1"] == len(better) and row_["keep"] == bool(better and res_["rarity"] in ("Rare", "Magic")), (text_[:90], row_["t1"], row_["keep"], [(x["tier"], x["tiers"]) for x in res_["mods"]]))
    if res_["mods"] and res_["rarity"] in ("Rare", "Magic"): kinds.setdefault(res_["item_class"], []).append((row_["keep"], row_["top"]))
check(not any(k for c_ in ("Waystones", "Tablet") for k, _t in kinds[c_]) and all(t_ and "T1" not in t_ for _k, t_ in kinds["Waystones"]) and any(k for c_, v_ in kinds.items() if c_ not in ("Waystones", "Tablet", "Jewels") for k, _t in v_), kinds)
jewel_ = "Item Class: Jewels\nRarity: Rare\nDoom Eye\nSapphire\n--------\nItem Level: 80\n--------\n{ Prefix Modifier \"Chilling\" (Tier: 1) }\n10(8-12)% increased Cold Damage\n"
check(not TL.scan_row(AX.analyze_item(jewel_, a.affixes, a.pool, a.extra))["keep"] and TL.scan_row(AX.analyze_item(jewel_, a.affixes, a.pool, a.extra), 0)["keep"], "a jewel only when no T1 is asked for")
pages = {p["text"]: p for p in a.tabs._pages}
check("Stash sweep" in pages and not pages["Stash sweep"]["hidden"] and "Stash scanner" not in pages, "Safe: the sweep, not the scanner that moves the mouse")
class Lbl:
    def __init__(s): s.kw = {}
    def config(s, **k): s.kw.update(k)
    configure = config
    def cget(s, k): return s.kw.get(k, "")
tags, spoken, put = [], [], []
a._tag = lambda text, color: tags.append((text, color))
a.voice = type("Vo", (), {"say": lambda s, t, vol: spoken.append(t) or True, "problem": ""})()
a._clip_put = lambda t: put.append(t)
a.sw_btn, a.sw_note = Lbl(), Lbl()
def ring(name, *mods, ilvl=80):
    return f"Item Class: Rings\nRarity: Rare\n{name}\nTopaz Ring\n--------\nRequires: Level 60\n--------\nItem Level: {ilvl}\n--------\n" + "".join(mods)
LIFE = '{ Prefix Modifier "Virile" (Tier: 1) — Life }\n+130(120-139) to maximum Life\n'
COLD = '{ Suffix Modifier "of the Ice" (Tier: 2) — Elemental, Cold, Resistance }\n+40(36-40)% to Cold Resistance\n'
RARITY = '{ Suffix Modifier "of Plunder" (Tier: 3) }\n8(6-10)% increased Rarity of Items found\n'
def copied(text):
    tags.clear(); spoken.clear(); a.q.put(("copied", text)); a._poll(); return tags[-1][0] if tags else None
a._helper_look(); check(not a._ears, "nothing is read before the sweep starts")
check(copied(ring("Doom Loop", LIFE, COLD)) is None and a.sc_rows == [], "a copy without a sweep is nobody's business")
a._sw_toggle(); a._helper_look()
check(a.sw_on and a._ears and "Done" in a.sw_btn.kw["text"], a.sw_btn.kw)
a.vars["sc_min_t1"].set(1); a.vars["sc_craft"].set(True)
got = copied(ring("Doom Loop", LIFE, COLD))
check(got.startswith("Keeper") and "1" in got and spoken == ["Keeper."] and len(a.sc_rows) == 1 and a.sc_rows[0]["keep"], (got, spoken))
got = copied(ring("Dire Twirl", RARITY)); check(got.startswith("No") and spoken == [] and len(a.sc_rows) == 2, (got, spoken))
got = copied(ring("Dire Twirl", RARITY)); check("Already" in got and len(a.sc_rows) == 2, got)
check(copied("just some text") is None and copied("") is None and len(a.sc_rows) == 2, "not an item: nothing happens")
a.vars["sc_min_t1"].set(2); a._sc_rejudge()
check(a.sc_rows[0]["keep"], "1 T1 isn't enough now, but two stats players want and room for more: still worth crafting on")
a.vars["sc_craft"].set(False); a._sc_rejudge(); check(not a.sc_rows[0]["keep"], "that switched off: no keeper")
a.vars["sc_min_t1"].set(1); a._sc_rejudge(); check(a.sc_rows[0]["keep"], "and back: nothing has to be copied again")
a.vars["sc_cls"].set("Boots"); a._sc_rejudge(); check(not a.sc_rows[0]["keep"], "another item type"); a.vars["sc_cls"].set("Any"); a._sc_rejudge()
a.q.put(("check", ring("Gale Turn", LIFE))); a._poll(); check(len(a.sc_rows) == 3, "F6 reads it in, too, while the sweep is on")
a._sw_toggle(); a._helper_look()
check(not a.sw_on and not a._ears and put and put[-1] == '"doom loop|gale turn"', put)
check("2 keepers" in a.sw_note.kw["text"] and "paste" in a.sw_note.kw["text"].lower(), a.sw_note.kw)
a._sw_toggle(); check(a.sw_on and len(a.sc_rows) == 3, "started again: it goes on with the same tab"); a._sw_toggle()
a._sw_clear(); check(a.sc_rows == [] and not a.sw_on, "a new tab")
n = len(put); a._sw_toggle(); a._sw_toggle(); check(len(put) == n and "No items" in a.sw_note.kw["text"], a.sw_note.kw)
# more keepers than one search holds: the button gives the next part each time
a.sc_rows = [dict(row, cls="Rings") for row in rows]; a.vars["rx_limit"].set(61)
a._sc_search_text(); a._sc_search_text(); a._sc_search_text()
check(put[-3:] == [parts[0][0], parts[1][0], parts[0][0]], put[-3:])
a.vars["rx_limit"].set(250)

# ---------------------------------------------------------------- asking the market about the best ones, one after the other
class Now:
    def __init__(self, target=None, daemon=None, args=()): self.t, self.a = target, args
    def start(self): self.t(*self.a)
real_thread = m.threading.Thread; m.threading.Thread = Now
a.after = lambda ms, fn=None, *x: fn() if fn and ms == 0 else None
a._sw_clear(); a._sw_toggle()
for nm, mods in (("Doom Loop", (LIFE, COLD)), ("Gale Turn", (LIFE,)), ("Dire Twirl", (RARITY,))): copied(ring(nm, *mods))
a._sw_toggle()
asked, answers = [], {}
a.sc_best_note = Lbl()
def work(job, prices, show=None, tell=None):
    asked.append(job["info"]["name"]); show(dict(answers.get(job["info"]["name"], {"error": "Unknown: only 2 rares like this are listed: too few to learn what sells.", "finishes": []}), job=job))
a._ap_work = work
a._g_prices = lambda: {"chaos orb": .04}
answers["Doom Loop"] = {"error": "", "as_is": None, "counts": [], "n": 9, "finishes": [{"verdict": ("worth", "sells for more than even an unlucky craft costs"), "cost": .1, "bad": .3, "sell": 2.0, "sellers": 8, "unknown": [], "add": [], "p": .5}]}
a._sc_ask()
check(asked == ["Doom Loop", "Gale Turn"] and not a.ap_busy, ("only those worth it", asked))
by = {row["name"]: row for row in a.sc_rows}
text, color = a._sc_market(by["Doom Loop"])
check("Worth crafting" in text and "8 sellers" in text and "≈ 2.0 div" in text and "about" not in text and color == m.GREEN, text)
fin = lambda key, why, **k: dict({"verdict": (key, why), "cost": 24.8, "bad": 50.0, "value": 10.0, "sell": 20.0, "sellers": 6, "unknown": [], "add": []}, **k)
text, _c = a._sc_market({"market": {"finishes": [fin("no", "x"), fin("worth", "y", sell=90.0)]}})
check(text.startswith("Worth crafting") and "14.8 div" in text and "40.0 div" in text and "10.0 div" in text and "24.8" not in text, ("the better of the two; the item's own value apart", text))
text, _c = a._sc_market({"market": {"finishes": [fin("unknown", "your item has no price", unknown=["your item"], value=None)]}})
check(text == "Unknown: your item has no price.", text)
text, _c = a._sc_market(by["Gale Turn"]); check("too few to learn" in text and "Worth" not in text, text)
check(a._sc_market(by["Dire Twirl"])[0] == "", "not asked about")
answers["Doom Loop"] = {"error": "The trade site is busy (wait 60 s).", "finishes": []}; asked.clear(); a._sc_ask()
check(asked == ["Doom Loop"] and not a.ap_busy and a.sc_queue == [] and "busy" in a.sc_best_note.cget("text"), ("busy: no more questions", asked, a.sc_best_note.kw))
a._g_prices = lambda: {}; asked.clear(); a._sc_ask(); check(asked == [] and "Load prices" in a.sc_best_note.cget("text"), "no prices: nothing is asked")
print(ok, "checks passed")
