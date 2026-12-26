# The game in its other nine languages: real copied items are written in each of them with the game's own words (data/PoE2_game_words.json) and
# read back. They have to come out as the same item. Run: python tests/smoke_lang.py
import json, os, re, sys
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__, encoding="utf-8").read().split("a=m.App()")[0])
import poe2_lang as LN, poe2_affixes as AX
sys.path.insert(0, os.path.dirname(__file__))
from other_language import other
ROOT = os.path.dirname(os.path.dirname(__file__))
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1
DATA = os.path.join(ROOT, "data")
P, X, D = AX.ModPool(), AX.ModExtra(), AX.AffixData()
with open(os.path.join(ROOT, "tests", "real_items.txt"), encoding="utf-8") as f:
    ITEMS = f.read().strip("\n").split("\n=====\n")
OTHERS = [x for x in LN.RARITY if x != "English"]
check(len(OTHERS) == 9 and all(LN.words(DATA, x) for x in OTHERS) and LN.words(DATA, "English") is None and LN.words(DATA, "Klingon") is None, "all nine")
check(LN.words("/nowhere", "Deutsch") is LN.words(DATA, "Deutsch"), "kept")

# ---------------------------------------------------------------- numbers with their ranges, as Ctrl+Alt+C shows them
de, fr = LN.words(DATA, "Deutsch"), LN.words(DATA, "Français")
for w, line, want in ((de, "+130(120-139) zu maximalem Leben", "+130(120-139) to maximum Life"), (de, "+130 zu maximalem Leben", "+130 to maximum Life"),
                      (de, "+42(41-45)% zu Feuerwiderstand (rune)", "+42(41-45)% to Fire Resistance (rune)"),
                      (de, "Das ist kein Wert mit 5", None), (de, "", None)):
    check(w.stat(line) == want, (line, w.stat(line)))
ko = LN.words(DATA, "한국어")       # Korean says the seconds first: "for 4 seconds 20% of that amount"
for line, want in (("4초 동안 상실량의 20(15-25)%를 가호로 획득", "20(15-25)% of that amount as Guard for 4 seconds"),
                   ("효과 만료 시 6초 동안 현재 룬 수호의 35(30-40)%와 동일한 가호 획득", "Gain Guard equal to 35(30-40)% of Current Runic Ward for 6 seconds when Effect ends")):
    check(ko.stat(line) == want, ("numbers swapped", line, ko.stat(line)))
check(de.base("Topasring", whole=True) == "Topaz Ring" == de.base("Viriler Topasring des Eises") and de.base("Edler Topasring", whole=True) == "", "part of a name can be another base")
check(LN.key("+130(120-139) to maximum Life") == LN.key("# to maximum Life") == LN.key("+(10-19) to maximum Life"), LN.key("+130(120-139) to maximum Life"))
check(LN.key("-9(-10--8)% maximum Player Resistances") == "#% maximum player resistances", LN.key("-9(-10--8)% maximum Player Resistances"))

# ---------------------------------------------------------------- there and back: a real item in the words of another language, read again
def shape(text):
    """What the app makes of an item: type, base, level, and each mod's stat, side and tier."""
    r = AX.analyze_item(text, D, P, X)
    return (r["item_class"], AX.find_base(text, AX.parse_item(text), P), r["rarity"], r["ilvl"], r.get("open"),
            sorted((x["kind"], str(x["family"]), str(x["tier"])) for x in r["mods"]))
done = {}
for lang in OTHERS:
    w = LN.words(DATA, lang); same = tried = 0
    for text in ITEMS:
        if re.search(r"^Unidentified", text, re.M):
            continue
        text = AX.plain_copy(text)
        there = other(text, w, lang)
        if there is None:
            continue
        check(LN.item_language(there) == lang, (lang, there[:120]))
        back, missed = w.read(there)
        back, strange = AX.english_names(back, P, X)
        missed += strange
        tried += 1
        if not missed:
            want, got = shape(text), shape(back)
            check(got == want, (lang, want, got, there, back))
            same += 1
    done[lang] = (same, tried)
print(done)
check(all(s >= .85 * t and t >= 25 for s, t in done.values()), done)

# ---------------------------------------------------------------- copied in a real game in another language (tests/real_korean.txt, from a player): the first ones the lists were tried on
def real(text):
    back, missed = LN.words(DATA, LN.item_language(text)).read(AX.plain_copy(text)); return AX.english_names(back, P, X) + (missed,)
KOREAN = open(os.path.join(ROOT, "tests", "real_korean.txt"), encoding="utf-8").read().strip("\n").split("\n=====\n")
way, strange, missed = real(KOREAN[0]); r = AX.analyze_item(way, D, P, X)
check(not strange and not missed and (r["item_class"], r["base"], r["rarity"], r["ilvl"]) == ("Waystones", "Waystone (Tier 15)", "Rare", 81), (strange, missed, way))
check([(x["kind"], x["name"], x["tier"], len(x["lines"])) for x in r["mods"]] == [("Prefix", "Frostbitten", 1, 1), ("Prefix", "Destructive", 1, 2), ("Prefix", "Puncturing", 1, 1), ("Suffix", "of the Unwavering", 1, 2),
      ("Suffix", "of Sleet", 1, 1), ("Suffix", "of Overpowering", 1, 1)], r["mods"])
MODS = {k: m.TL.MapMods(X.maps.get(k, [])) for k in ("Waystones", "Tablet")}
found = lambda text, kind: sorted(MODS[kind].by_key[k]["name"] for k in MODS[kind].read(text)["have"])
check(MODS["Waystones"].read(way)["totals"] == {"rarity": 37, "waystones": 80, "pack": 9, "effectiveness": 26} and len(found(way, "Waystones")) == 6, MODS["Waystones"].read(way))
WANT_KO = [("Waystones", "Waystone (Tier 15)", "Rare", 81, ["Shattering", "Frostbitten", "Destructive", "of Shocking", "of the Unwavering", "of the Prism"]),
           ("Tablet", "Expedition Tablet", "Rare", 79, ["Collector's", "Elevated", "of Runes", "of Knowledge"]),
           ("Amulets", "Lapis Amulet", "Unique", 81, []), ("Jewels", "Sapphire", "Rare", 81, ["Lethal", "Chilling", "of Snowbreathing", "of Enchanting"])]
for text, (cls, base, rarity, ilvl, names) in zip(KOREAN[1:], WANT_KO):
    text, strange, missed = real(text); r = AX.analyze_item(text, D, P, X)
    check(not strange and not missed and (r["item_class"], r["base"], r["rarity"], r["ilvl"]) == (cls, base, rarity, ilvl) and [x["name"] for x in r["mods"]] == names and all(x["tier"] == 1 for x in r["mods"]), (cls, strange, missed, r))
amulet = real(KOREAN[3])[0]; check("Ligurium Talisman" in amulet and "+35(30-35) to Spirit" in amulet and "Grants Skill: Level 18 Self Sacrifice" in amulet and "Life Regeneration is applied to Energy Shield instead" in amulet, amulet)
# a white waystone: "Monster Level: 79" isn't a mod nobody knows (no roller got past it)
for lang in OTHERS:
    white = other(next(t for t in ITEMS if "Rarity: Normal\nWaystone (Tier 15)" in t), LN.words(DATA, lang), lang); check(LN.words(DATA, lang).read(white)[1] == [], (lang, white))

# ---------------------------------------------------------------- every base, unique and essence the app knows has its name in each language, but for those that share one with another there
import poe2_vaal as VA
V = VA.Corruption(); BASES = {b: cls for cls in P.data for b in P.data[cls]}; ESSENCES = set(json.load(open(os.path.join(DATA, "PoE2_essences.json"), encoding="utf-8"))["essences"])
UNIQUES = {u for t in V.unique_types() for u in V.uniques[t]}
for lang in OTHERS:
    w = LN.words(DATA, lang); there = set(w.items.values()); shared = {"Español": 46, "Português": 22, "日本語": 21, "Deutsch": 15, "Français": 15, "한국어": 8}.get(lang, 4)
    check(len(set(BASES) - there) <= shared and len(UNIQUES - there) <= 4 and not ESSENCES - there, (lang, len(set(BASES) - there), sorted(set(BASES) - there)[:9], sorted(UNIQUES - there), sorted(ESSENCES - there)[:5]))
    here = {v: k for k, v in w.items.items()}
    check(all(w.base(here[b], whole=True) == b for b in BASES if b in there), (lang, "each of them read back"))
for name, want in (("오커 셉터", ("Ochre Sceptre", "Sceptres")), ("원숙한 오커 셉터 - 얼음", ("Ochre Sceptre", "Sceptres"))):               # a magic one, too: the base inside its name
    got = LN.words(DATA, "한국어").read(f"아이템 종류: 셉터\n아이템 희귀도: 마법\n{name}\n--------\n아이템 레벨: 80")[0]
    check(AX.find_base(got, AX.parse_item(got), P) == want[0] and f"Item Class: {want[1]}" in got, (name, got))
check("The Road Warrior" in UNIQUES and [LN.words(DATA, x).base(n) for x, n in (("한국어", "도로의 전사"), ("Français", "Arbalète extravagante"))] == ["The Road Warrior", "Extravagant Crossbow"], "renamed since the lists were made")

# ---------------------------------------------------------------- every stat that can roll on gear, once, at its best tier
LISTED = set(LN.words(DATA, "Deutsch").d["items"].values())
def stats():
    seen = set()
    for cls in P.data:
        if cls in ("Waystones", "Tablet", "Relics"):
            continue
        for base, one in P.data[cls].items():
            if base not in LISTED:
                continue
            for side in ("prefix", "suffix"):
                best = {}
                for r in one.get(side, []):
                    if r[1] in X.names and r[3] > 0 and r[2] >= best.get(r[0], (0, 0))[0]:
                        best[r[0]] = (r[2], r[1])
                for fam, (_lvl, mid) in best.items():
                    if (cls, fam) not in seen:
                        seen.add((cls, fam)); yield cls, base, side, fam, mid
LOT, WANT = {}, {}
for cls, base, side, fam, mid in stats():
    LOT.setdefault(fam + X.names[mid][1], (cls, base, side, fam, mid))
es = LN.words(DATA, "Español"); twin, _m = es.read("Clase de objeto: Botas\nRareza: Raro\nX\nZapatos afilados\n--------\nNivel de objeto: 80\n--------\n+130(120-139) a la vida máxima")
check("Item Class: Boots" in twin and "Zapatos afilados" in twin and "Item Level: 80" in twin, ("one name for two bases: the type is known, the base isn't", twin))
def roll(line):
    return re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", lambda k: f"{k[1]}({k[1]}-{k[2]})", line)
for lang in OTHERS:
    w = LN.words(DATA, lang); good = unknown = 0
    for cls, base, side, fam, mid in LOT.values():
        name, lines = X.names[mid][0], [roll(x) for x in X.names[mid][1].split(" / ")]
        text = "\n".join([f"Item Class: {cls}", "Rarity: Rare", "Doom Loop", base, "--------", "Item Level: 84", "--------",
                          f'{{ {side.capitalize()} Modifier "{name}" (Tier: 1) — Life }}'] + lines)
        there = other(text, w, lang)
        back, missed = w.read(there) if there else ("", ["?"])
        back, strange = AX.english_names(back, P, X)
        missed += strange
        if missed:
            unknown += 1
            continue
        if base not in w.items.values():
            continue                                     # one of two bases with the same name
        want, got = WANT.setdefault(text, None) or shape(text), shape(back)
        WANT[text] = want
        if want[1] and want[5][0][1] != "None":
            check(got == want, (lang, want, got, there, back))
            good += 1
    print(lang, good, "stats read right,", unknown, "unknown (a run stops there)")
    check(good > 300 and unknown <= .06 * (good + unknown), (lang, good, unknown))

# ---------------------------------------------------------------- a run in a German game: it stops at the hit, and at a line it can't read
import queue
exec(open(__file__, encoding="utf-8").read().split("a=m.App()")[1].split('print("T1 phys:"')[0].replace("a.clog", "a=m.App(); a.clog", 1))
ENGLISH, seen = GAME.copy, []
def german(g):
    Game.copy_en(g)
    clip["t"] = STRANGE(other(clip["t"], de, "Deutsch")); seen.append(clip["t"])
Game.copy_en, Game.copy, STRANGE = Game.copy, german, lambda t: t
def runs(targets, need=1, **k):
    done, n = run(targets, need, **k)
    return done, n
Game.copy = Game.copy_en
done_en, n_en = runs([phys])
Game.copy = german
done, n = runs([phys])
check(n == n_en and done[2:4] == done_en[2:4], ("the same as in English", done, n, done_en, n_en))
check("Seltenheit" in seen[-1] and a._game_lang == "Deutsch", a._game_lang)
STRANGE = lambda t: t.replace("erhöhter physischer Schaden", "ganz neuer Wert") if t else t
done, n = runs([phys])
check("German" not in str(done) and "Deutsch" in str(done) and "ganz neuer Wert" in str(done) and "My regex" in str(done) and n <= 1, ("a line it doesn't know: it stops", done, n))
STRANGE = lambda t: t
# the settings follow the game, the stash search gets the game's own names
a.q.put(("language", "Deutsch")); a.lang_note = type("L", (), {"config": lambda s, **k: setattr(s, "t", k["text"])})(); a._save_config = lambda **k: None; a._poll()
check(a.vars["game_lang"].get() == "Deutsch" and a.lang_note.t == "Deutsch", "seen from the item")
raw = other(AX.plain_copy(next(x for x in ITEMS if "Rarity: Magic" in x and "Item Class: Rings" in x or "Rarity: Magic" in x)), de, "Deutsch")
text = a._tr(raw); row = a._sc_judge(AX.analyze_item(text, a.affixes, a.pool, a.extra), text, {"min_t1": 0, "cls": ""})
check(row["name"] == raw.split("\n")[2] and a._raw(text) == raw, (row["name"], raw.split("\n")[2]))
check(a._tr("Item Class: Rings\nRarity: Rare\nX\nTopaz Ring\n--------\n").startswith("Item Class: Rings") and a._game_lang == "English", "and back")
print(ok, "checks passed")
