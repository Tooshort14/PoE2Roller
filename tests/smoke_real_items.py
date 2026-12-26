# What the game really copies (tests/real_items.txt: 50 items from the owner's character and stash, read with Ctrl+Alt+C on
# 22 Dec 2026, patch 1.0.0c, and a player's gloves with a rune in them, 23 Dec 2026) against what the app expects: the line above each mod (name, tier, tags), the text of each
# mod, and the item's own lines. After a patch: read some items again and add them. Run: python tests/smoke_real_items.py
import os, re, sys
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__, encoding="utf-8").read().split("GAME=Game()")[0])
import poe2_affixes as AX, poe2_prices as PR, poe2_regex as RX, poe2_trade as TR
import poe2_roller as m
import tempfile
m.DATA_DIR = tempfile.mkdtemp()
m.CONFIG_FILE = os.path.join(m.DATA_DIR, "config.json")
count = 0


def check(cond, msg):
    global count
    if not cond:
        print("FAIL", msg)
        raise SystemExit(1)
    count += 1


with open(os.path.join(os.path.dirname(__file__), "real_items.txt"), encoding="utf-8") as f:
    ITEMS = f.read().strip("\n").split("\n=====\n")
P, XTRA, DATA = AX.ModPool(), AX.ModExtra(), AX.AffixData()
NAMES = {**P.rune_names, **XTRA.names}


def known(cls, base, rune=""):
    if cls in ("Waystones", "Tablet"):
        return RX.known_maps(XTRA.maps[cls], cls == "Waystones")
    pools = [P.with_rune(cls, base, rune)] if base else list({id(p): p for p in P.data[cls].values()}.values())
    return RX.known_union(pools, NAMES, own=P.own_lines(cls, base), implicits=P.implicits(base))


def rec(text, cls, base="", item=None, mode="chaos"):
    return RX.recognize(RX.Search(text), known(cls, base), NAMES, cls, base, mode, item, 82, 0, P.slots(cls, base))


def item(name):
    return next(t for t in ITEMS if name in t)


# ---------------------------------------------------------------- the mods: header and lines, letter for letter
seen = {"gear": 0, "maps": 0}
for text in ITEMS:
    info = AX.parse_item(text)
    cls, maps = info["item_class"], info["item_class"] in ("Waystones", "Tablet")
    if info["rarity"] == "Unique":
        continue
    base = "" if maps else AX.find_base(text, info, P)
    check(maps or base, ("the base is known", text[:120]))
    K = known(cls, base, P.rune_named(AX.rune_kind_of(text)))
    for side, name, _frac, lines in RX.item_mods(text):
        head = re.sub(r" — \d+% Increased(?= \})", "", re.sub(r"^\{ (?:Fractured|Desecrated|Crafted) ", "{ ", lines[0]))
        real = sorted(re.sub(r" — Unscalable Value$", "", l) for l in lines[1:])
        mine = [m for m in K.mods if m.side == side and m.name == name and len(m.lines) == len(real)
                and all(any(l == long for _c, long, _s in RX._rolls(d)[1]) for l, d in
                        zip(real, sorted(m.lines, key=lambda d: next((i for i, l in enumerate(real) if AX.template(RX.short(l))
                                                                      == AX.template(RX.short(RX._rolls(d)[1][0][1]))), 9))))]
        if not mine:
            check(lines[0].startswith("{ Desecrated"), ("a mod with exactly these lines", cls, name, real,
                                                        [m.lines for m in K.mods if m.name == name][:4]))
            continue
        made = RX._head(mine[0].side, mine[0].name, mine[0].tier, mine[0].tags)
        check(made == head, ("the line above the mod", cls, head, made))
        seen["maps" if maps else "gear"] += 1
check(seen["gear"] >= 75 and seen["maps"] >= 80, seen)
# the tier Item check, the helper and the scanner read is the one the game shows (a rune's stats have one name for all tiers)
rows = [(row, text) for text in ITEMS for row in AX.analyze_item(text, DATA, P, XTRA)["mods"] if row["game_tier"]]
for row, text in rows:
    check(row["tier"] == int(row["game_tier"]), ("the game's tier", row["name"], row["lines"], row["tier"], row["game_tier"], text[:80]))
check(len(rows) >= 80, len(rows))

# ---------------------------------------------------------------- the item's own lines
PROPERTY = re.compile(r"^(?!Item |Rarity|Quality|Sockets|Currently|Lasts|Consumes|Recovers)([A-Z][A-Za-z ]+): ")
labels = lambda l: {x.split(":")[0] for x in (l if isinstance(l, tuple) else (l,)) if x}
from_mods = {"Elemental Damage", "Fire Damage", "Cold Damage", "Lightning Damage"}
for text in ITEMS:
    info = AX.parse_item(text)
    cls = info["item_class"]
    if cls in ("Waystones", "Tablet"):
        continue
    base = AX.find_base(text, info, P)
    real = {m.group(1) for m in map(PROPERTY.match, text.split("\n")) if m}
    own = P.own_lines(cls, base)
    always = set().union(*(labels(l) for l in own if not isinstance(l, tuple)))
    rest = {re.sub(r"\d[\d.]*", "#", l) for l in text.split("\n")}
    check(always <= real | rest, ("on the real item too", cls, base, always - real - rest))
    maybe = set().union(set(), *map(labels, own)) | from_mods
    check(real <= maybe | {"Grants Skill"} if info["rarity"] == "Unique" else real <= maybe, ("known", cls, base, real - maybe))
for cls, base, line in (("Sceptres", "Rattling Sceptre", "Grants Skill: Level # Skeletal Warrior Minion"),
                        ("Wands", "Dueling Wand", "Grants Skill: Level # Spellslinger"),
                        ("Staves", "Roaring Staff", "Grants Skill: Level # Unleash"),
                        ("Traps", "Urn Trap", "Grants Skill: Shrapnel Trap"),
                        ("Traps", "Urn Trap", "Grants Skill: Level # Release Toxins")):
    check(line in P.own_lines(cls, base), (base, line, P.own_lines(cls, base)))
check("Grants Skill: Shrapnel Trap" in P.own_lines("Traps"), ("every trap has that", P.own_lines("Traps")))

# "Grants Skill: Level 18 Skeletal Warrior Minion": a sceptre that always matches was given a price for rolling it
for cls, base, text, line in (("Sceptres", "Rattling Sceptre", "minion", "Skeletal Warrior Minion"),
                              ("Wands", "Withered Wand", "chaos", "Chaos Bolt"),
                              ("Wands", "Withered Wand", '"grants skill"', "Chaos Bolt"),
                              ("Traps", "Urn Trap", "shrapnel", "Shrapnel Trap"), ("Belts", "Heavy Belt", "charm", "Charm Slot"),
                              ("Belts", "Heavy Belt", '"charm slot"', "Charm Slot"), ("Belts", "", '"charm slot"', "Charm Slot")):
    r = rec(text, cls, base)
    check(r.status() == "done" and r.rows[0].kind == "have" and line in r.rows[0].own, (cls, base, text, r.status(), vars(r.rows[0])))
    r = rec(f'"level: \\d" "!{text.strip(chr(34))}"', cls, base)
    check(r.status() == "never" and line in r.why_never(), ("and it can't be kept out", cls, base, text, r.status(), r.why_never()))
check(rec('"minion"', "Sceptres", "Stoic Sceptre").status() == "exact", "that one grants Discipline")
check(rec('"chaos spell"', "Wands", "Withered Wand").status() == "exact", "the skill's name isn't the mod")
check(rec('"of the prodigy" "!level \\d+ skel"', "Sceptres", "Rattling Sceptre").status() == "never", "whatever its level is")
check(rec('"purity of fire"', "Sceptres", "Shrine Sceptre").rows[0].kind == "unknown", "one of four sceptres with that name")
check("some" in " ".join(p.note for p in rec('"purity of fire"', "Sceptres", "Shrine Sceptre").rows[0].pieces),
      [vars(p) for p in rec('"purity of fire"', "Sceptres", "Shrine Sceptre").rows[0].pieces])
r = rec('"[23] charm slot"', "Belts", "Heavy Belt")
check(r.rows[0].kind == "unknown", ("how many is the belt's own roll", r.rows[0].kind))
belt = item("Heavy Belt")
check(rec('"charm slot"', "Belts", "Heavy Belt", belt).rows[0].kind == "have", "the item says it")
check(rec('"[23] charm slot"', "Belts", "Heavy Belt", belt).status() == "never", "and this one has 1")
check(rec('"m life" "charm effect"', "Belts", "Heavy Belt").status() == "exact", "mods about charms still have to roll")
r = rec('"of joy" "minion"', "Sceptres", "Rattling Sceptre", item("Rattling Sceptre"))
check(r.rows[1].kind == "have", "read from the item")

# a ring needs no level by itself, but its mods do: "Requires: Level 64" can be there
for text in ("requires", "require"):
    check(rec(text, "Rings", "Ruby Ring").rows[0].kind == "unknown", (text, rec(text, "Rings", "Ruby Ring").rows[0].kind))
    check(rec(text, "Rings", "Ruby Ring", item("Armageddon Coil")).rows[0].kind == "have", "this one says it")
check(not any("Requires" in str(l) for l in P.own_lines("Jewels", "Emerald")), "a jewel never does")

# two elements share one line: "Elemental Damage: 3-7 (fire), 2-37 (lightning)"
r = rec('"elemental damage"', "Bows", "Gemini Bow")
check(r.status() == "unknown", ("two mods of other elements bring that line as well", r.status()))
for text in ("elemental", "lightning", "fire", '"fire damage"', "damage", '"adds"', '"elemental damage with"'):
    check(rec(text, "Bows", "Gemini Bow").status() in ("exact", "done"), (text, rec(text, "Bows", "Gemini Bow").status()))

# ---------------------------------------------------------------- tags and tiers
check(rec('"fix modifier.*charm"', "Belts", "Heavy Belt").status() == "exact", "the Charm tag is shown")
check(rec('"^\\{.*charm"', "Belts", "Heavy Belt").status() == "done", "the line above the charm slots has it on every belt")
check(rec('"!^\\{.*flask"', "Belts", "Heavy Belt").status() != "unknown" and not rec('"^\\{.*flask"', "Belts", "Heavy Belt").rows[0].tags,
      "the Flask tag isn't")
way = known("Waystones", "")
check({m.tier for m in way.mods} == {1}, "a waystone can only get one version of a mod, so all of them say Tier: 1")
r = rec('"1[5-9]\\(.*extra fire"', "Waystones")
check(r.rows[0].pieces[0].tiers == "" and "Extra Fire" in r.rows[0].pieces[0].text, vars(r.rows[0].pieces[0]))
for text in ('"!monster"', '"!level"', '"!revives"'):
    check(rec('"pack size: \\+[3-9]\\d" ' + text, "Waystones").status() == "never", (text, "every waystone says that"))
real = item("Lost Vector")
check(rec('"pack size: \\+[2-9]\\d" "!reflect"', "Waystones", item=real).status() == "noodds", "a waystone like that is fine")
check(RX.Search('"pack size: \\+[2-9]\\d" "!curse"').matches(real) and not RX.Search('"!\\(-8--6\\)"').matches(real), "as the box does")

# ---------------------------------------------------------------- what the stash search box sees (tried in the game, 22 Dec 2026)
hit = lambda text, copy: RX.Search(text).matches(copy)
vest, trap, jewel, amethyst, relic = (item(n) for n in ("The Rat Cage", "Urn Trap", "Rapture Eye", "Amethyst Ring", "of Charity"))
for text, copy in (('"grants skill: level \\d+ arctic"', item("Shiversting")), ('"\\(7-6\\)"', relic),
                   ('"requires: level 20"', amethyst), ('"shrapnel trap"', trap), ('"elemental damage: 3-7 .fire., 2"', trap),
                   ('"requires: level 16, 19 dex, 19 int$"', trap),
                   ('"evasion rating: 571"', vest), ('"level 33, 40$"', vest), ('"level 33, .*\\d"', vest),
                   ('"monster level: 79" "!revives available: 0"', item("Twisted Compass")), ('"unidentified"', next(
                       t for t in ITEMS if "Unidentified" in t))):
    check(hit(text, copy), ("found there too", text))
# a line ends after a number that a mod changed ("40 (augmented) Dex"), and the help text at the bottom isn't searched
for text, copy in (('"40 dex"', vest), ('"dex"', vest), ('"level 33, .*[a-z]"', vest), ('"augmented"', vest), ('"54 dex"', vest),
                   ('"passive skill tree"', jewel), ('"place this item on"', relic), ('"map device"', real)):
    check(not hit(text, copy), ("not found there either", text))
for text in ITEMS:
    lines = RX.seen_lines(text) + RX.fixed_lines(text)
    for words in ("Right click", "Place into", "Place this", "Can be used", "killing monsters", "augmented"):
        check(not any(words in l for l in lines), (words, text[:80], [l for l in lines if words in l]))
check("Corrupted" in RX.seen_lines(real) and "Fractured Item" in RX.seen_lines(item("Tempest Guardian")), "a state is searched")
check({"25% increased Pin Duration", "Sockets: S"} <= set(RX.seen_lines(item("Kamasan Tiara"))), "a rune's stat too")
r = rec('"skill"', "Jewels", "Emerald", jewel)
check(r.rows[0].kind == "stat", ("a jewel's help text says Passive Skill Tree", r.rows[0].kind, [p.text for p in r.rows[0].pieces]))
for cls, base, text in (("Life Flasks", "Ultimate Life Flask", "charges"), ("Life Flasks", "Ultimate Life Flask", "recovers"),
                        ("Mana Flasks", "Ultimate Mana Flask", '"has \\d+ charges"'), ("Charms", "Thawing Charm", "charges"),
                        ("Charms", "Thawing Charm", "lasts")):
    r = rec(text, cls, base, mode="ta")
    check(r.rows[0].kind == "have", (cls, text, "every one says that", vars(r.rows[0])))
check(rec('"charges gained"', "Life Flasks", "Ultimate Life Flask", mode="ta").status() == "exact", "but not the mod")
r = rec('"spell dam" "!int"', "Wands", "Dueling Wand")
check(r.status() == "exact" and r.rows[2].implied, ("with a mod that lowers the requirement the line ends before Int", r.status()))
check(rec('"havoc" "!int"', "Wands", "Dueling Wand", item("Viper Goad")).status() == "done", "his wand has that mod: no Int to find")
check(rec('"spell dam" "!requires: level"', "Wands", "Dueling Wand").status() == "never", "the rest of it stays")

# ---------------------------------------------------------------- items your character can't use
SENTENCE = "You cannot use this item. Its stats will be ignored"
GERMAN = "Ihr könnt diesen Gegenstand nicht benutzen, seine Werte werden ignoriert"            # any other sentence there
check(sum(SENTENCE in t for t in ITEMS) == 1, "one of the real ones has it")


def read(text):
    """What the app makes of a copy in an English game."""
    return m.App._tr(types.SimpleNamespace(_game_lang="English", _game_speaks=lambda lang: None), text)


def locked(text, sentence=SENTENCE, end="\n"):
    lines = text.split("\n")
    return end.join(lines[:2] + [sentence, "--------"] + lines[2:])


for text in ITEMS:
    for t in [text] if SENTENCE in text else [locked(text), locked(text, end="\r\n"), locked(text, GERMAN)]:
        plain = AX.plain_copy(t)
        check(SENTENCE not in plain and "Ihr könnt" not in plain, ("taken out", plain[:120]))
        if t is text:
            continue
        check(plain.replace("\r", "") == text, ("and nothing else", plain[:200]))
        check(AX.parse_item(t)["name"] == AX.parse_item(text)["name"] and PR._base_line(read(t)) == PR._base_line(text), "its name")
        check(RX.fixed_lines(t) == RX.fixed_lines(text) and RX.seen_lines(t) == RX.seen_lines(text), "and its lines")
    check(AX.plain_copy(text) == text or SENTENCE in text, ("other items stay as they are", text[:120]))
for text in ("", "nothing", "Item Class: Charms\nRarity: Normal\nThawing Charm\n--------\nLasts 3 Seconds\n--------\nItem Level: 3\n"):
    check(AX.plain_copy(text) == text, text)
charm = next(t for t in ITEMS if SENTENCE in t)
check(AX.parse_item(charm)["name"] == "Examiner's Ruby Charm of the Foliage", AX.parse_item(charm)["name"])
check(AX.find_base(charm, AX.parse_item(charm), P) == "Ruby Charm", "its base")
unique = locked(item("Sine Aequo"))
index = TR.StatIndex({})
check(TR.build_query(unique, index)[0]["query"]["name"] == "Sine Aequo", "the price check looks for the unique, not for the sentence")
print(count, "checks passed")
