# My regex in a game that isn't in English: the player's own search text is in the game's language, and the app knows the game's mods in English. Is every
# part recognized as the same stat, tier and chance as its English twin? And an English text, which finds nothing there? Run: python tests/smoke_myregex.py (or
# with some languages behind it: 한국어)
import os, random, re, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests")]
import poe2_affixes as AX, poe2_guide as GD, poe2_lang as LN, poe2_regex as RX, poe2_search as SE, poe2_tools as TL, poe2_vaal as VA
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1
DATA, OTHERS = os.path.join(ROOT, "data"), [x for x in LN.RARITY if x != "English"]
D, P, X, V, E = AX.AffixData(), AX.ModPool(), AX.ModExtra(), VA.Corruption(), GD.load_essences()
KOREAN = open(os.path.join(ROOT, "tests", "real_korean.txt"), encoding="utf-8").read().strip("\n").split("\n=====\n")
def known(cls):
    return RX.known_union(list({id(p): p for p in P.data[cls].values()}.values()), X.names, own=P.own_lines(cls, ""), implicits=P.implicits(""))
def means(search, cls, k, **more):
    return RX.recognize(search, k, X.names, cls, **more)
said = lambda rec: [(r.kind, r.unsure, [(p.text, p.side, p.tiers, p.known, p.note) for p in r.pieces]) if r.kind not in ("never", "unknown") else (r.kind,) for r in rec.rows]

# ---------------------------------------------------------------- the item as the game wrote it, in every language: what the search box doesn't look at
for lang in OTHERS:
    w = LN.words(DATA, lang)
    top = {v: k for d in (w.d["top"], w.d["labels"]) for k, v in d.items()}
    space = "\u202f:" if lang == "Français" else ":"
    level = top["Item Level:"].replace(":", space)
    item = f"{top['Item Class:']} x\n{top['Rarity:']} y\nz\n--------\n{level} 82\n--------\n{{ a \"b\" }}\nstat 1,5(1,2-1,8)% c\n{{ a \"b\" }}\nstat 2,5(1,2-1,8)% c\n--------\nHelp for this jewel."
    def find(text):
        a, b = RX.Search(text).matches(item), RX.Search(text).matches(item.replace("\n", "\r\n"))              # the real game ends its lines with \r\n
        check(a == b, (lang, text, "the line ends make a difference")); return a
    check(not find('"help for"') and find('"!help for"'), (lang, "the help text at the bottom isn't searched"))
    check(find('"ilvl: 82"') and find("ilvl:82") and not find('"ilvl: 8"') and not find('"ilvl: 81"'), (lang, "the short way to ask for an item level"))
    check(find('"stat 1,5%"') and find('"5\\(1,2"') and not find('"stat 1,6%"'), (lang, "a roll with a comma, with and without its range"))
two = "아이템 종류: 반지\n아이템 희귀도: 희귀\nx\n--------\n아이템 레벨: 82\n--------\n{ 접두어 속성 부여 \"a\" }\n생명력 최대치 +30(20-40)\n{ 접미어 속성 부여 \"b\" }\n생명력 최대치 +50(40-60)\n"
check(RX.Search('"생명력 최대치 \\+80"').matches(two) and not RX.Search('"생명력 최대치 \\+80"').matches(two.replace('{ 접두어 속성 부여 "a" }', "{ 고정 속성 부여 }")), "two mods with one stat count added up, too, as in English; a base's own line doesn't")

ASKED = [x for x in OTHERS if x in sys.argv[1:]] or OTHERS
GEAR = [c for c in D.class_names() if c in P.data]
rng = random.Random(7)
for lang in ASKED:
    t0, w, S = time.time(), LN.words(DATA, lang), SE.native(DATA, lang, X, P, V, E)
    # ------------------------------------------------------------ the app's own texts: the same stat, tiers and chance as in English, roll by roll
    same = 0
    for cls in GEAR if lang == "한국어" else ("Bows", "Rings", "Jewels", "Body Armours"):
        fams, k = D.families(cls), known(cls)
        for fam in rng.sample(fams, min(len(fams), 2 if lang == "한국어" else 6)):
            for tiers in (("T1",), ("T1", "T2")):
                here, there = S.stat_regex(fam, tiers, fams), TL.stat_regex(fam, tiers, fams)
                if not here or any(f in fams for f in S.also_finds(here, fam, fams)) or TL.also_finds(there, fam, fams):
                    continue
                a, b = means(S.asked(RX.Search(f'"{here}"')), cls, k), means(RX.Search(f'"{there}"'), cls, k)
                if b.rows[0].kind == "have":                               # a flask's own "Currently has 75 Charges" in English: nobody has a flask in another language yet
                    continue
                if b.rows[0].kind in ("never", "unknown"):                 # only a rune brings it to this type
                    check(a.rows[0].kind in ("never", "unknown") and a.dist == b.dist, (lang, cls, fam.label(), here, said(a)))
                    continue
                check(a.dist == b.dist and (said(a) == said(b) or " / " in fam.label()) and a.status() == b.status(),       # a mod of two lines: it can go by the other one
                      (lang, cls, fam.label(), here, said(a), said(b), a.status(), b.status()))
                check([a.per_orb(r) for r in a.rows] == [b.per_orb(r) for r in b.rows], (lang, cls, here, "the odds"))
                c = means(S.asked(RX.Search(f'"{there}"')), cls, k)          # the English text in this game: it finds nothing (or a line that looks like it), and the app says so
                like = {m.id for m in k.mods for line, _words in S._shown(m.id) if m.weight and re.search(there, line.replace(".", ","), re.I)}
                check(c.rows[0].kind == "stat" if like else c.rows[0].kind in ("unknown", "never") and c.blocked()[0] == "doubt", (lang, there, said(c), like))
                same += 1
    # ------------------------------------------------------------ words of his own: found in every mod that has them, in its lines or in its name
    for cls in ("Rings", "Gloves"):
        k = known(cls); ids = [m.id for m in k.mods]
        for _n in range(12):
            i = rng.choice(ids); line = rng.choice(S.lines(i)); words = [x for x in re.split(r"[\s\d()#+%-]+", line) if len(x) > 1]
            if not words:
                continue
            word = rng.choice(words)
            rec = means(S.asked(RX.Search(f'"{SE.plain(word)}"')), cls, k)
            hits = {m for m, dist in rec.dist.items() if any(bits & 1 for bits in dist)}
            low = word.casefold()
            tags = {m.id for m in k.mods if any(low in S.tags.get(t, "").casefold() for t in m.tags.split(", "))}
            every = {m.id for m in k.mods if low in (S.kinds[m.side.title() + " Modifier"] + w.d["tier"]).casefold()}           # "Modificador de Prefixo": in the line above each
            check(hits == {m for m in ids if any(low in x.casefold() for x in [*S.lines(m), S.names[m][0]])} | tags | every, (lang, cls, word, len(hits)))
    # ------------------------------------------------------------ about the item itself
    base = next(iter(P.data["Rings"])); k, own = known("Rings"), {v: n for n, v in w.d["items"].items()}
    top = {v: n for d in (w.d["top"], w.d["labels"]) for n, v in d.items()}
    for text, kind in ((f'"{own.get(base, w.name(base))}"', "item"), (f'"{top["Item Level:"]} 8\\d"', "item"), (f'"{top["Rarity:"]} {next(n for n, v in w.d["rarity"].items() if v == "Rare")}"', "item"),
                       (f'"{next(n for n, v in w.types.items() if v == "Rings")}$"', "item"), (f'"{next(n for n, v in w.types.items() if v == "Bows")}$"', "never")):
        rec = means(S.asked(RX.Search(text)), "Rings", k, base=base)
        check([r.kind for r in rec.rows] == [kind], (lang, text, said(rec)))
    print(f"{lang}: {same} texts are read as their English twins, {time.time() - t0:.0f} s")
    check(same > 25, (lang, same))

# ---------------------------------------------------------------- waystones and tablets
S, ko = SE.native(DATA, "한국어", X, P, V, E), LN.words(DATA, "한국어")
MAPS = {kind: TL.MapMods(rows) for kind, rows in X.maps.items()}
for kind, M in MAPS.items():
    k = RX.known_maps(X.maps[kind], kind == "Waystones")
    for key in M.by_key:
        rec = RX.recognize(S.asked(RX.Search(S.maps[kind].regex([key]))), k, X.names, kind, mode="wr")
        hits, twins = {m for m, dist in rec.dist.items() if any(dist_ & 1 for dist_ in dist)}, S.maps[kind].also([key])
        mine = {t["id"] for one in [key, *twins] for t in M.by_key[one]["tiers"]}
        rolls = any(m.weight for m in k.mods if m.id in mine)                # else only the Well of Souls brings it
        check({t["id"] for t in M.by_key[key]["tiers"]} <= hits <= mine and rec.rows[0].kind == ("stat" if rolls else "never"), (kind, key, hits ^ mine, said(rec)))
rec = RX.recognize(S.asked(RX.Search('"아이템 희귀도: \\+(4[5-9]|[5-9]\\d|\\d{3,})%"')), RX.known_maps(X.maps["Waystones"], True), X.names, "Waystones", mode="wr")
check([(r.kind, r.pieces[0].text) for r in rec.rows] == [("total", "Item Rarity 45% or more")], said(rec))

# ---------------------------------------------------------------- with an item of a real Korean game: what stays on it is known word for word
def on(text, n, search=True):
    raw = AX.plain_copy(KOREAN[n].replace("\n", "\r\n")); english = AX.english_names(ko.read(raw)[0], P, X)[0]; cls = AX.parse_item(english)["item_class"]
    k = RX.known_maps(X.maps[cls], cls == "Waystones") if cls in X.maps else known(cls)
    s = S.asked(RX.Search(text), english, {english: raw}.get) if search else RX.Search(text)
    return RX.recognize(s, k, X.names, cls, AX.find_base(english, AX.parse_item(english), P), "wr" if cls in X.maps else "chaos", english)
JEWEL = 4
check(on('"냉기 피해"', JEWEL).status() == "done" and on('"냉기 피해" "시전 속도"', JEWEL).status() == "done", "the jewel has both already")
rec = on('"냉기 피해" "화염 피해"', JEWEL); check([r.kind for r in rec.rows] == ["stat", "stat"] and rec.status() == "exact" and rec.per_orb(rec.rows[1]) > 0, said(rec))
check([r.kind for r in on('"사파이어" "찬란한 지혜" "아이템 레벨: 81" "ilvl: 81"', JEWEL).rows] == ["item", "have", "item", "item"], said(on('"사파이어" "찬란한 지혜" "아이템 레벨: 81" "ilvl: 81"', JEWEL)))
check([r.kind for r in on('"!사파이어" "아이템 레벨: 82"', JEWEL).rows] == ["never", "never"] and "keeps that out" in on('"!사파이어"', JEWEL).why_never(), "a base he keeps out, and another level: no orb ever helps")
check([r.kind for r in on('"cold damage"', JEWEL).rows] == ["unknown"] and [r.kind for r in on('"cold damage"', JEWEL, False).rows] == ["stat"], "English words in a Korean game")
rec = on('"부활 횟수: 0" "몬스터 레벨: 79" "감전 지대"', 0); check([r.kind for r in rec.rows][2] == "stat" and "never" not in [r.kind for r in rec.rows], said(rec))
# a requirement in the game's own words: the line is on the item for good, and only a mod that lowers it takes its end away
bow = ("아이템 종류: 활\n아이템 희귀도: 희귀\n찬란한 노래\n{}\n--------\n요구 사항: 레벨 79, 민첩 163\n--------\n아이템 레벨: 82\n--------\n"
       "{{ 접두어 속성 부여 \"무거운\" (등급: 8) — 피해, 물리, 공격 }}\n물리 피해 45(40-49)% 증가\n")
raw = bow.format(next(n for n, v in ko.d["items"].items() if v == "Fanatic Bow")); english = AX.english_names(ko.read(raw)[0], P, X)[0]
KB = RX.Known(P.data["Bows"]["Fanatic Bow"], X.names, own=P.own_lines("Bows", "Fanatic Bow"))
rec = RX.recognize(S.asked(RX.Search('"!민첩 163"'), english, {english: raw}.get), KB, X.names, "Bows", "Fanatic Bow", item=english)
twin = RX.recognize(RX.Search('"!163 dex"'), KB, X.names, "Bows", "Fanatic Bow", item=english)
check([r.kind for r in rec.rows] == [r.kind for r in twin.rows] == ["keep out", "stat"] and rec.per_orb(rec.rows[1]) == twin.per_orb(twin.rows[1]) > 0, (said(rec), said(twin)))
# the goal of a run: the item's own text decides, and the lists say what one more orb can do
goal = RX.Goal(RX.Search('"냉기 피해" "화염 피해"'), lambda cls, base, item=None: known(cls), X.names, lambda cls, text: "", mode="ta",
               asked=lambda text: S.asked(RX.Search('"냉기 피해" "화염 피해"'), text, RAW.get))
def magic(*mods):
    raw = "아이템 종류: 주얼\n아이템 희귀도: 마법\n냉각시키는 사파이어\n--------\n아이템 레벨: 81\n--------\n" + "".join(mods)
    english = AX.english_names(ko.read(raw)[0], P, X)[0]; RAW[english] = raw
    return english, raw
RAW, COLD = {}, '{ 접두어 속성 부여 "냉각시키는" (등급: 1) — 피해, 원소, 냉기 }\n냉기 피해 10(8-12)% 증가\n'
english, raw = magic(COLD)
check(not goal.hits(raw) and not goal.can_finish(english, "Suffix"), "fire damage is a prefix, too: an Augmentation can't bring it")
goal = RX.Goal(RX.Search('"냉기 피해" "시전 속도"'), goal.known_for, X.names, goal.base_of, mode="ta", asked=lambda text: S.asked(RX.Search('"냉기 피해" "시전 속도"'), text, RAW.get))
check(goal.can_finish(english, "Suffix") and not goal.can_finish(english, "Prefix") and goal.blocked(english) is None, "cast speed is a suffix")
# which words nothing in the game has: another language, or a slip
check(S.unheard(RX.Search('"cold damage|냉기 피해" "!extra cold" "\\d"')) == ["cold damage", "extra cold"] and S.unheard(RX.Search('"^경로석" "감전 지대|얼음" "ilvl: 80" "등급: 1"')) == [], S.unheard(RX.Search('"^경로석" "감전 지대|얼음" "ilvl: 80" "등급: 1"')))
print(ok, "checks passed")
