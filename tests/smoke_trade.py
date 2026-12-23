# Price check: trade stat matching and the search link (offline: a sample of the trade site's stat list).
# Run: python tests/smoke_trade.py
import json, os, sys, tempfile, urllib.parse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import poe2_trade as TR

# Real entries from the live list (2026-12-14): no "+" in texts, and local/global crit share one text.
RAW = {"result": [
    {"id": "explicit", "entries": [
        {"id": "explicit.stat_3299347043", "text": "# to maximum Life", "type": "explicit"},
        {"id": "explicit.stat_1050105434", "text": "# to maximum Mana", "type": "explicit"},
        {"id": "explicit.stat_4015621042", "text": "#% increased Energy Shield", "type": "explicit"},
        {"id": "explicit.stat_4052037485", "text": "# to maximum Energy Shield (Local)", "type": "explicit"},
        {"id": "explicit.stat_1509134228", "text": "#% increased Physical Damage", "type": "explicit"},
        {"id": "explicit.stat_1940865751", "text": "Adds # to # Physical Damage", "type": "explicit"},
        {"id": "explicit.stat_3372524247", "text": "#% to Fire Resistance", "type": "explicit"},
        {"id": "explicit.stat_210067635", "text": "#% increased Attack Speed (Local)", "type": "explicit"},
        {"id": "explicit.stat_681332047", "text": "#% increased Attack Speed", "type": "explicit"},
        {"id": "explicit.stat_587431675", "text": "#% increased Critical Hit Chance", "type": "explicit"},
        {"id": "explicit.stat_2375316951", "text": "#% increased Critical Hit Chance", "type": "explicit"}]},
    {"id": "fractured", "entries": [
        {"id": "fractured.stat_3299347043", "text": "# to maximum Life", "type": "fractured"}]}]}
ok = []


def check(c, what):
    assert c, what
    ok.append(what)


idx = TR.StatIndex(TR.parse_stats(RAW))
check(idx.find("93(92-100)% increased Energy Shield", local=True) == "explicit.stat_4015621042", "armour ES")
check(idx.find("+40 to maximum Energy Shield", local=True) == "explicit.stat_4052037485", "flat ES (Local)")
check(idx.find("+80 to maximum Life") == "explicit.stat_3299347043", "plus sign ignored")
storm = TR.StatIndex({"entries": [{"id": "explicit.s", "text": "Enemies in your Storms have #% to all Elemental Resistances",
                                   "type": "explicit"}]})        # (a sign further on in the line; the site writes none)
check([storm.find(f"Enemies in your Storms have {n}% to all Elemental Resistances") for n in ("-20", "-20(-25--15)", "(-25--15)")]
      == ["explicit.s"] * 3, "minus sign ignored, on an item and in our own data")
check(idx.find("12% increased Attack Speed", local=True) == "explicit.stat_210067635", "weapon speed is local")
check(idx.find("12% increased Attack Speed") == "explicit.stat_681332047", "glove speed is global")
check(idx.find_all("25% increased Critical Hit Chance") == ["explicit.stat_587431675", "explicit.stat_2375316951"],
      "same text twice: both ids")
check(idx.find("+120(100-129) to maximum Life", "fractured") == "fractured.stat_3299347043", "fractured stat")
check(TR.line_value("Adds 10(8-12) to 20(18-22) Physical Damage") == 15, "two-number line uses the average")
check(TR.line_value("+45(41-45)% to Fire Resistance") == 45, "rolled value, not the range")
BOW = ("Item Class: Bows\nRarity: Rare\nDoom Song\nWarmonger Bow\n--------\nItem Level: 82\n--------\n"
       '{ Prefix Modifier "Merciless" (Tier: 1) — Damage }\n175(170-179)% increased Physical Damage\n'
       '{ Prefix Modifier "Glinting" (Tier: 4) — Damage }\nAdds 10(8-12) to 20(18-22) Physical Damage\n'
       '{ Suffix Modifier "of the Kiln" (Tier: 2) — Elemental, Fire, Resistance }\n+45(41-45)% to Fire Resistance\n'
       '{ Suffix Modifier "of Odd" (Tier: 1) — Misc }\nSomething the trade site lacks\n'
       '{ Suffix Modifier "of Unmaking" (Tier: 1) — Critical }\n30(28-32)% increased Critical Hit Chance\n')
q, used, skipped = TR.build_query(BOW, idx, 90, category_weapon=True)
f = q["query"]["stats"][0]["filters"]
check(q["query"]["type"] == "Warmonger Bow", "rare: search the base type")
check([x["id"] for x in f] == ["explicit.stat_1509134228", "explicit.stat_1940865751", "explicit.stat_3372524247"],
      "weapon uses local stats")
check([x["value"]["min"] for x in f] == [157, 13, 40], "minimums at 90%")
check(skipped == ["Something the trade site lacks"], "unknown line reported, not searched")
g = q["query"]["stats"][1]
check(g["type"] == "count" and g["value"] == {"min": 1} and [x["value"]["min"] for x in g["filters"]] == [27, 27]
      and len(g["filters"]) == 2, "twin crit ids: any one of them (count group)")
url = TR.search_url(q, "Conquerors of Wraeclast")
check(url.startswith("https://www.pathofexile.com/trade2/search/poe2/Conquerors%20of%20Wraeclast?q=")
      and json.loads(urllib.parse.unquote(url.split("?q=", 1)[1])) == q, "search link round-trips")
# cache: a fresh file is used without downloading; a missing one with fetch=False fails cleanly
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "trade_stats.json")
    data = TR.parse_stats(RAW)
    data["fetched"] = 1_000_000
    json.dump(data, open(p, "w"))
    check(len(TR.load_stats(p, now=1_000_100)["entries"]) == 12, "cached list used while fresh")
    try:
        TR.load_stats(os.path.join(d, "none.json"), fetch=False)
        check(False, "no cache, no fetch should fail")
    except ValueError:
        ok.append("no cache and no download fails cleanly")
print(f"{len(ok)} checks passed")
