# Craft odds overlay: exact outcomes, icon cache (fake trade site) and the window, with stubbed tkinter.
import os, json, tempfile
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
import poe2_overlay as OV, poe2_affixes as AX
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1

# a tiny made-up pool: (family, id, level, weight, groups)
POOL = {"prefix": [["Life", "Life1", 1, 100, ["Life"]], ["Life", "Life2", 40, 100, ["Life"]],
                   ["Mana", "Mana1", 1, 100, ["Mana"]], ["Spell", "Spell1", 1, 50, ["Spell"]]],
        "suffix": [["Fire", "Fire1", 1, 100, ["Fire"]], ["Cold", "Cold1", 1, 100, ["Cold"]],
                   ["Speed", "Speed1", 60, 100, ["Speed"]]]}
NAMES = {"Life1": ["Hale", "+(10-19) to maximum Life"], "Life2": ["Stout", "+(60-79) to maximum Life"],
         "Mana1": ["Blue", "+(10-20) to maximum Mana"], "Spell1": ["Apprentice's", "(5-9)% increased Spell Damage"],
         "Fire1": ["of Fire", "+(10-15)% to Fire Resistance"], "Cold1": ["of Ice", "+(10-15)% to Cold Resistance"],
         "Speed1": ["of Haste", "(5-8)% increased Cast Speed"]}
def mod(mid):
    for k in ("prefix", "suffix"):
        for m in POOL[k]:
            if m[1] == mid:
                return tuple(m[:4]) + (tuple(m[4]), k)
rare = {"rarity": "rare", "mods": [mod("Life2"), mod("Fire1")], "locked": set()}

r = OV.outcomes(rare, POOL, 82, "Exalted", "Orb", None, NAMES, [{"Spell1"}])
adds = {x["text"]: x["p"] for x in r["rows"]}
# open: Mana 100, Spell 50, Cold 100, Speed 100 (Life and Fire groups taken) -> 350
check(abs(adds["#% increased Spell Damage"] - 50 / 350) < 1e-9 and abs(r["hit"] - 50 / 350) < 1e-9, adds)
check("+# to maximum Life" not in adds, "taken group can't roll")
check(r["rows"][0]["target"] and r["rows"][0]["text"].startswith("#% increased Spell"), "target first")
r = OV.outcomes(rare, POOL, 50, "Exalted", "Orb", None, NAMES)
check("#% increased Cast Speed" not in {x["text"] for x in r["rows"]} and r["hit"] is None, "item level 50: no Speed")
r = OV.outcomes(rare, POOL, 82, "Exalted", "Orb", "Dextral Exaltation (suffix)", NAMES)
check({x["text"] for x in r["rows"]} == {"+#% to Cold Resistance", "#% increased Cast Speed"}, "suffix only")
r = OV.outcomes(rare, POOL, 82, "Exalted", "Perfect", "Sinistral Exaltation (prefix)", NAMES)
check(r["ok"] and all(x["kind"] == "prefix" for x in r["rows"]), "Perfect: top tier of a type is never excluded")
r = OV.outcomes(rare, POOL, 82, "Exalted", "Orb", "Greater Exaltation (2 mods)", NAMES, [{"Spell1"}])
check(abs(sum(x["p"] for x in r["rows"]) - 2) < 1e-9 and r["what"] == "Adds two mods", "two mods added")
check(r["hit"] > 50 / 350, "two tries beat one")
r = OV.outcomes(rare, POOL, 82, "Chaos", "Orb", None, NAMES, [{"Fire1"}])
rem = [x for x in r["rows"] if x["kind"] == "remove"]
check(len(rem) == 2 and all(abs(x["p"] - 0.5) < 1e-9 for x in rem), rem)
check(r["hit"] > 0.5, "Fire stays half the time, or is re-added")
r = OV.outcomes(rare, POOL, 82, "Chaos", "Orb", "Whittling (removes the lowest level mod)", NAMES)
check([x["text"] for x in r["rows"] if x["kind"] == "remove"] == ["Removes +#% to Fire Resistance"], "lowest goes")
lock = dict(rare, locked={"Life2"})
r = OV.outcomes(lock, POOL, 82, "Annulment", "Orb", "Sinistral Annulment (removes a prefix)", NAMES)
check(not r["ok"] and "prefix" in r["why"], "fractured prefix can't be annulled")
check(OV.check(rare, "Fracturing") == (False, "Needs a rare with 4+ mods, none fractured"), "fracture needs 4")
four = {"rarity": "rare", "mods": [mod("Life2"), mod("Mana1"), mod("Fire1"), mod("Cold1")], "locked": set()}
r = OV.outcomes(four, POOL, 82, "Fracturing", "Orb", None, NAMES)
check(len(r["rows"]) == 4 and abs(r["rows"][0]["p"] - 0.25) < 1e-9, "each mod 25%")
check(not OV.check(rare, "Regal")[0] and OV.check({"rarity": "magic", "mods": [mod("Life1")], "locked": set()},
                                                    "Regal")[0], "regal on magic only")
check(not OV.check(dict(rare, corrupted=True), "Exalted")[0], "corrupted")
check(OV.currency_name("Exalted", "Greater") == "Greater Exalted Orb" and
      OV.currency_name("Annulment", "Perfect") == "Orb of Annulment", "names")
check(OV.omen_name("Dextral Exaltation (suffix)") == "Omen of Dextral Exaltation", "omen name")
check(OV.stat_label("Life2", "Life", NAMES) == "+# to maximum Life", "label")

# icons: trade site item list -> picture files, fetched once
static = {"result": [{"id": "Currency", "entries": [
    {"id": "exalted", "text": "Exalted Orb", "image": "/gen/image/abc/exalted.png"},
    {"id": "chaos", "text": "Chaos Orb", "image": "https://web.poecdn.com/gen/image/x/chaos.png"}]},
    {"id": "Ritual", "entries": [{"id": "omen-dex", "text": "Omen of Dextral Exaltation", "image": "/gen/image/d.png"}]}]}
calls = []
def fetch(url):
    calls.append(url)
    return json.dumps(static).encode() if url == OV.STATIC_URL else b"\x89PNG\r\n\x1a\n" + b"x" * 20
d = tempfile.mkdtemp()
ic = OV.IconCache(d, fetch)
import threading
done = threading.Event()
ic.ask(["Exalted Orb", "Omen of Dextral Exaltation", "Mirror of Nothing"], lambda got: done.set())
done.wait(5)
check(ic.get("Exalted Orb") and ic.get("Omen of Dextral Exaltation") and not ic.get("Mirror of Nothing"), calls)
check("https://web.poecdn.com/gen/image/abc/exalted.png" in calls, calls)
n = len(calls)
check(ic.ask(["Exalted Orb"]) is False and len(calls) == n, "cached: no download")
ic2 = OV.IconCache(d, fetch)
done.clear(); ic2.ask(["Chaos Orb"], lambda got: done.set()); done.wait(5)
check(OV.STATIC_URL not in calls[n:], "item list cached for a week")
def down(url):
    raise OSError("offline")
ic3 = OV.IconCache(tempfile.mkdtemp(), down)
done.clear(); ic3.ask(["Exalted Orb"], lambda got: done.set()); done.wait(5)
check(ic3.failed == "offline" and not ic3.get("Exalted Orb"), "offline: drawn orbs instead")

# the window, on a real base
a = m.App()
a.clog.enabled = False
a.icons = OV.IconCache(tempfile.mkdtemp(), down)        # no real downloads in tests
text = """Item Class: Rings
Rarity: Rare
Vortex Loop
Sapphire Ring
--------
Item Level: 82
--------
{ Prefix Modifier "Stout" (Tier: 5) — Life }
+65(60-79) to maximum Life
{ Suffix Modifier "of the Kiln" (Tier: 7) — Elemental, Fire, Resistance }
+12(11-15)% to Fire Resistance
"""
a.open_odds(text)
ov = a.odds_win
check(ov is not None and ov.item["rarity"] == "rare" and len(ov.item["mods"]) == 2, ov and ov.item)
check(ov.kind == "Exalted", ov.kind)
ov.pick_omen("Dextral Exaltation (suffix)"); ov.pick("Chaos")
check(ov.kind == "Chaos" and ov.omen is None, "omen reset on new currency")
before = len(a.pl_steps)
ov.pick("Exalted"); ov.pick_tier("Greater"); ov.pick_omen("Sinistral Exaltation (prefix)"); ov.to_planner()
check(a.pl_steps[-1] == {"kind": "Exalted", "tier": "Greater", "omen": "Sinistral Exaltation (prefix)",
                         "repeat": "Once", "max": 1} and len(a.pl_steps) == before + 1, a.pl_steps[-1])
a.open_odds("not an item")
check(a.odds_win is ov, "no item: nothing changes")
check(any(x[0] == "odds" for x in a.HK_ACTIONS) and m.DEFAULTS["hk_odds"] == "f11", "hotkey")
print(f"{ok} checks passed")
