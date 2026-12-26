# The app's own search texts in a game that isn't in English: every stat of every item type, every waystone and tablet mod and every Vaal enchantment, in
# all nine languages, tried on the lines the game's own files have for all that can be on such an item. Run: python tests/smoke_search.py (or with some
# languages behind it: 한국어)
import os, re, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import poe2_affixes as AX, poe2_guide as GD, poe2_lang as LN, poe2_regex as RX, poe2_search as SE, poe2_tools as TL, poe2_vaal as VA, poe2_voice as VO
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1
DATA, OTHERS = os.path.join(ROOT, "data"), [x for x in LN.RARITY if x != "English"]
D, P, X, V, E = AX.AffixData(), AX.ModPool(), AX.ModExtra(), VA.Corruption(), GD.load_essences()
GEAR = [c for c in D.class_names() if c not in ("Waystones", "Tablet")]
MAPS = {k: TL.MapMods(rows) for k, rows in X.maps.items()}
SIDES = ("prefix", "suffix")
check(SE.native(DATA, "English", X, P) is None and SE.native("/nowhere", "Klingon", X, P) is None, "English has its own, and without the words there is none")

def rolls(line):
    """[(its numbers without their ranges, the line as an item has it)] at the lowest, a middle and the highest roll: "(5-9)" -> "5(5-9)", "7(5-9)", "9(5-9)"."""
    out = []
    for at in (0, .5, 1):
        def one(k):
            places = max(len(x.split(".")[1]) if "." in x else 0 for x in k.groups())
            return f"{float(k[1]) + (float(k[2]) - float(k[1])) * at:.{places}f}({k[1]}-{k[2]})"
        text = re.sub(r"\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\)", one, line)
        out.append(([float(n) for n in re.findall(r"\d+(?:\.\d+)?", re.sub(r"\([-\d.]+\)", "", text))], text))
    return sorted(out, key=lambda x: x[0])
words = lambda line: LN.key(line)
label = lambda stat: re.sub(r"\(-?[\d.]+--?[\d.]+\)|-?\d+(?:\.\d+)?", "#", stat)                    # as the page calls what isn't in the app's own lists

# all that can be on an item of each type: what rolls on it, runes' mods, the Well of Souls', Bloodmarks', Vaal Orbs', essences', and what its bases have themselves
def all_on(cls, own):
    pools = [*P.data[cls].values(), *P.rune_pools.get(cls, {}).values(), *X.des_pools.get(cls, {}).values()]
    out = {r[1] for p in {id(p): p for p in pools}.values() for s in SIDES for r in p.get(s, ())} | set(V.pool(cls)[0])
    out |= {r[1] for key in X.blood_bases.get(cls, {}).values() for r in X.blood_pools.get(key, ())} | {r[1] for e in E.values() for r in e["classes"].get(cls, ())}
    return out | {own[t] for t in P.own_mods(cls)}

total = 0
ASKED = [x for x in OTHERS if x in sys.argv[1:]] or OTHERS
for lang in ASKED:
    t0, w = time.time(), LN.words(DATA, lang)
    S = SE.native(DATA, lang, X, P, V, E)
    check(SE.Native is type(S) and S.words is w, lang)
    shown, english = {i: m[1].split(" / ") for i, m in w.names.items()}, {i: m[3].split(" / ") for i, m in w.names.items()}
    ways = {l: rolls(l) for both in (shown, english) for i in both for l in both[i]}
    own, said, calls = {m[3]: i for i, m in w.names.items() if m[2] == "implicit"}, {}, {i: label(m[3]) for i, m in w.names.items()}
    keys = {i: {words(l) for l in shown[i]} for i in shown}
    for i, name in calls.items():                                        # what the page calls a mod: {its name: the words of all the mods it can be}
        said.setdefault(name, set()).update(keys[i])
    on = {cls: sorted(all_on(cls, own)) for cls in GEAR}
    # ---------------------------------------------------------------- gear: a wanted roll is found, a lower one isn't, and another line is told
    count = longest = told = 0
    for cls in GEAR:
        fams = D.families(cls)
        for fam in fams:
            for tiers in (("T1",), ("T1", "T2")):
                rx = S.stat_regex(fam, tiers, fams)
                check(bool(rx) == bool(TL.stat_regex(fam, tiers, fams)), (lang, cls, fam.label(), "a text where English has one", rx))
                if not rx:
                    continue
                count, longest = count + 1, max(longest, len(rx))
                RX.Search(f'"{rx}"')                                     # the app's own reader of search texts takes it
                find, exact, low, mine = re.compile(rx, re.I).search, re.compile(rx).search, {}, {r["Mod ID"] for r in fam.rows(tiers)}
                for i in mine:                                           # also when the game's box minds small and large letters
                    check(all(any(exact(ways[l][at][1]) for l in shown[i]) for at in (0, -1)), (lang, cls, rx, "doesn't find", shown[i]))
                    for l, there in zip(shown[i], english[i]):       # the line it goes by, and the lowest number that counts
                        if find(ways[l][-1][1]):
                            slot = 1 if "# to #" in AX.template(there) else 0
                            low[AX.template(there)] = slot, min(low.get(AX.template(there), (0, 1e9))[1], ways[there][0][0][slot])
                there = re.compile(TL.stat_regex(fam, tiers, fams), re.I).search
                for i in set(P.tiers_of(fam)) - mine:                    # a tier he didn't ask for, at its highest roll: only where the English text finds it, too
                    check(not any(find(ways[l][-1][1]) for l in shown[i]) or any(there(ways[l][-1][1]) for l in english[i]), (lang, cls, rx, "finds another tier", shown[i]))
                also = S.also_finds(rx, fam, fams)
                told += bool(also)
                named = set().union(*(keys[r["Mod ID"]] for f in also if f in fams for r in f.rows(AX.TIERS)),
                                    *(said[x] for x in [f.label() for f in also if f not in fams] + [calls[i] for i in mine]))
                for i in on[cls]:
                    for l, there in zip(shown[i], english[i]):
                        if find(ways[l][-1][1]):                         # its best roll; then the lower ones, too
                            slot, least = low.get(AX.template(there), (0, None))
                            check(least is not None or words(l) in named, (lang, cls, fam.label(), rx, "finds something else without a word", l, there, [f.label() for f in also]))
                            for (_n, text), (nums, _t) in zip(ways[l], ways[there]):
                                check(least is None or not find(text) or nums[slot] >= least, (lang, cls, rx, "finds a roll that is too low", text, least))
    # ---------------------------------------------------------------- waystones and tablets
    twins = 0
    for kind, M in S.maps.items():
        check(set(M.by_key) == set(MAPS[kind].by_key), "the same choices as in English")
        for f in M.fams:
            sn = M.snippet(f["key"])
            find, exact, own_names = re.compile(sn, re.I).search, re.compile(sn).search, {n for t in f["tiers"] for n in t["name"].split("|")}
            check("$" not in sn, (lang, sn, "the game can write something behind the line: — Unscalable Value"))
            for t in f["tiers"]:
                check(all(any(exact(rolls(l)[at][1]) for l in t["text"].split(" / ")) for at in (0, -1)), (lang, kind, sn, t["text"]))
            also = set(M.also([f["key"]]))
            twins += bool(also)
            for o in M.fams:
                if o["key"] != f["key"]:
                    hit = any(find(x[1]) for t in o["tiers"] for l in t["text"].split(" / ") for x in rolls(l))
                    check(not hit or o["key"] in also, (lang, kind, sn, "finds another mod without a word", o["tiers"][0]["text"]))
                    check(not any(find(n) for t in o["tiers"] for n in t["name"].split("|") if n not in own_names), (lang, kind, sn, "is in another mod's name", o["tiers"][0]["name"]))
            check(not any(find(x.replace("#", "5")) for x in M.common), (lang, kind, sn, "is on every such item"))
    top = {v: k for k, v in w.d["labels"].items()}                       # a total at the top of a waystone, as the game writes it there
    for key, there in TL.HEADER_LABELS.items():
        find = re.compile(S.maps["Waystones"].total(key, 45)).search
        check([bool(find(f"{top[there + ':']} +{n}%")) for n in (9, 44, 45, 46, 100, 230)] == [False, False, True, True, True, True], (lang, key))
    # ---------------------------------------------------------------- Vaal enchantments, by their words
    for cls in GEAR:
        rows = V.pool(cls)[0]
        for i in rows:
            text, also = S.vaal([i], cls)
            find, exact = re.compile(text.strip('"'), re.I).search, re.compile(text.strip('"')).search
            check(RX.Search(text) and "$" not in text and all(any(exact(ways[l][at][1]) for l in shown[i]) for at in (0, -1)), (lang, cls, i, text, shown[i]))
            named = set().union(*(said[x] for x in [*also, calls[i]]))
            for o in on[cls]:
                check(not any(find(ways[l][-1][1]) and words(l) not in named for l in shown[o]), (lang, cls, text, "finds without a word", shown[o], also))
        if rows:
            text, also = S.vaal(rows, cls); check(RX.Search(text) and text.count('"') == 2 and not set(also) & {calls[o] for o in rows}, (lang, cls, "all of them"))
    # ---------------------------------------------------------------- mods by the names in the lines above them (Safe's live helper)
    quote, head = ("« ", " »") if lang == "Français" else ('"', '"'), {v: k for k, v in w.d["kinds"].items()}
    above = lambda side, name, flag="": (f"{{ {flag}{head[side.title() + ' Modifier']}{' :' * (lang == 'Français')} {quote[0]}{name}{quote[1]} "
                                         f"({w.d['tier']}1) — Abc }}").replace("«", "\u00ab").replace(" »", "\u202f»").replace("« ", "«\u202f")
    pairs = unsaid = 0
    for cls in P.data:
        base = next(iter(P.data[cls])); pool = GD.Pool(P.data[cls][base], 100)
        every = [(side, r[1]) for side in SIDES for r in pool.base[side] if r[1] in shown]
        heads = {(side, i): [above(side, n) for n in w.names[i][0].split("|")] for side, i in every}
        for side in SIDES:
            for name in dict.fromkeys(r[0] for r in pool.base[side]):
                want = GD.make_want(pool, side, name, 2, name)
                text, left, also = S.light_text(pool, [want])
                check(len(text) <= VO.BOX, (lang, cls, name, len(text)))
                if left:
                    unsaid += 1
                    continue
                find, shared = RX.Search(text).terms[0], {n.lower() for i in want.ids for n in w.names[i][0].split("|")} if also else set()
                for key, hs in heads.items():
                    pairs += 1
                    lit = [bool(find.rx.search(h)) for h in hs]
                    check(all(lit) if key[1] in want.ids else not any(lit) or shared & set(w.names[key[1]][0].lower().split("|")), (lang, cls, name, text, hs, lit))
    check(pairs > 40000 and unsaid < 40, (lang, pairs, unsaid))
    check(S.light_text(pool, [want])[0] and not re.search(S.light_text(pool, [want])[0].strip('"'), "x " + w.names[next(iter(want.ids))][0] + " x"),
          "a name on its own, in the item's own name, doesn't light it up")
    total += count
    print(f"{lang}: {count:,} gear searches (longest {longest} letters, {told} also find another stat and say so), {twins} waystone or tablet mods with a twin, {unsaid} stats "
          f"without a name of their own, {time.time() - t0:.0f} s")
check(total > 2400 * len(ASKED), total)

# ---------------------------------------------------------------- the player's own Korean items light up for what is on them, and for nothing else
KOREAN = open(os.path.join(ROOT, "tests", "real_korean.txt"), encoding="utf-8").read().strip("\n").split("\n=====\n")
ko = LN.words(DATA, "한국어"); S = SE.native(DATA, "한국어", X, P, V, E); W = S.maps["Waystones"]
lights = lambda text, item: RX.Search(text).matches(KOREAN[item])
for n, kind in enumerate(("Waystones", "Waystones", "Tablet")):
    have = set(MAPS[kind].read(ko.read(AX.plain_copy(KOREAN[n]))[0])["have"])
    lit = {k for k in MAPS[kind].by_key if lights(S.maps[kind].regex([k]), n)}
    check(lit == have and len(have) >= 4, (n, kind, lit ^ have))
    check(not any(re.search(S.maps[kind].snippet(k), KOREAN[n].split("\n")[-1]) for k in MAPS[kind].by_key), "not for the help text below it either")
jewel = AX.analyze_item(ko.read(AX.plain_copy(KOREAN[4]))[0], D, P, X); fams = D.families("Jewels")
lit = {(f.affix, f.family) for f in fams for t in (("T1",), ("T1", "T2")) if S.stat_regex(f, t, fams) and lights(f'"{S.stat_regex(f, t, fams)}"', 4)}
check(lit == {(m["kind"], m["family"]) for m in jewel["mods"]} and len(lit) == 4, ("a jewel's four stats, of all there are", lit))
key = lambda M, start: next(k for k, f in M.by_key.items() if f["text"].startswith(start))
shock, chill = key(MAPS["Waystones"], "Area has patches of Shocked"), key(MAPS["Waystones"], "Area has patches of Chilled")
check(W.snippet(shock) == "감전 지대", W.snippet(shock))
check([lights(W.regex([shock]), n) for n in (0, 1)] == [False, True] and [lights(W.regex([], [shock]), n) for n in (0, 1)] == [True, False], "wanted, and kept out")
check(lights(W.regex([chill], [], False, {"rarity": 30}), 0) and not lights(W.regex([chill], [], False, {"rarity": 40}), 0), "with a total of 37%")
check(not RX.Search(MAPS["Waystones"].regex([shock])).matches(KOREAN[1]), "the English text never found it")
light = '"여 .(%s). \\("'
check(S.around == ("여 .", r". \(") and lights(light % "치명상의|x", 4) and lights(light % "- 눈숨결", 4) and not lights(light % "치명상", 4), "a mod's name, as the game writes it above the mod")
print(ok, "checks passed")
