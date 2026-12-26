# Every mod the app knows, as the game's own files write it in its nine other languages (data/PoE2_game_mods.json), read back into English: its
# name, its lines and its numbers. Run: python tests/smoke_lang_mods.py
import json, os, re, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import poe2_affixes as AX, poe2_lang as LN, poe2_lang_mods as LM, poe2_regex as RX
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1
DATA, OTHERS = os.path.join(ROOT, "data"), [x for x in LN.RARITY if x != "English"]
P, X = AX.ModPool(), AX.ModExtra()
ENGLISH = LM._unpacked(DATA, "English")
known = {x[0] for x in ENGLISH}
ours = set(X.names) | set(P.rune_names) | {r["id"] for rows in X.maps.values() for r in rows}
check(ours <= known, ("a mod of the app without its names in other languages: run tools/build_lang_mods.py", sorted(ours - known)[:5]))
text = {x[0]: x[3] for x in ENGLISH}
bare = lambda t: re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", lambda k: "(%s-%s)" % tuple(sorted(k.groups(), key=float)), t)
old = [i for i in X.names if bare(text[i]) != bare(X.names[i][1]) and "Legacy" not in text[i]]
check(not old, ("the table and the app's mods are from two versions of the game", [(i, text[i], X.names[i][1]) for i in old[:3]]))

def rolled(line, at):
    """A mod's line on an item: "(120-139)" -> "130(120-139)"."""
    def one(k):
        places = max(len(x.split(".")[1]) if "." in x else 0 for x in k.groups())
        return f"{float(k[1]) + (float(k[2]) - float(k[1])) * at:.{places}f}({k[1]}-{k[2]})"
    return re.sub(r"\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\)", one, line)

# where each mod can be: its item type and a base of it
home = {}
for src in (P.data, {c: {b: p for b, p in v.items()} for c, v in P.rune_pools.items()}):
    for cls, bases in src.items():
        for base, pool in bases.items():
            for side in ("prefix", "suffix"):
                for r in pool.get(side, []):
                    home.setdefault(r[1], (cls, base))
for cls, pools in X.des_pools.items():
    for key, pool in pools.items():
        for side in ("prefix", "suffix"):
            for r in pool.get(side, []):
                home.setdefault(r[1], (cls, next((b for b, k in X.des_bases.get(cls, {}).items() if k == key), "")))
for cls, rows in X.maps.items():
    for r in rows:
        home.setdefault(r["id"], (cls, next(iter(P.data[cls]))))

unnamed, second = {}, set()
for lang in OTHERS:
    t0 = time.time(); w = LN.words(DATA, lang); took = time.time() - t0
    check(w.mods and set(RX.ITEM_CLASSES) - {"Relics", "Small Relics", "Medium Relics", "Large Relics"} <= set(w.types.values()), (lang, "every item type", set(RX.ITEM_CLASSES) - set(w.types.values())))
    word = {v: k for k, v in w.types.items()}
    quote = ("« ", " »") if lang == "Français" else ('"', '"')
    head = {v: k for k, v in w.d["kinds"].items()}
    tried = 0
    for (i, side, name, lines), (here, lines_here) in zip(ENGLISH, LM._unpacked(DATA, lang)["mods"]):
        if not lines_here:
            check(lang == "Português" and "SpiritReservationEfficiency" in i, (lang, i, "no words in the game's own file"))
            continue
        cls = home.get(i, ("Rings", ""))[0]
        for form in here.split("|"):
            for at in (0, .4, 1):
                kind = f"{side.capitalize()} Modifier" if side else "Corruption Enhancement"        # Vaal's, and "implicit": what the base brings itself
                item = (f"{next(k for k, v in w.d['top'].items() if v == 'Item Class:')} {word[cls]}\n{LN.RARITY[lang]} {next(k for k, v in w.d['rarity'].items() if v == 'Rare')}\n"
                        f"Xyz\nXyz\n--------\n{next(k for k, v in w.d['labels'].items() if v == 'Item Level:')} 80\n--------\n{{ {head[kind]}" +
                        (f" {quote[0]}{form}{quote[1]} ({w.d['tier']}1)" if side in ("prefix", "suffix") else "") + " — Xyz }\n" + "\n".join(rolled(x, at) for x in lines_here.split(" / ")))
                got, missed = w.read(item)
                tried += 1
                want = [rolled(x, at) for x in lines.split(" / ")]
                whole, got = got, got.split("\n--------\n")
                check(got[0].startswith(f"Item Class: {cls}\nRarity: Rare") and got[2].split("\n")[1:] == want and not missed, (lang, i, item, got, want, missed))
                named = lambda t: re.search(r'"(.*?)"', t).group(1) if side and name else name
                if named(whole) != name and (i, lang) not in second:      # "of the Locust" is a weapon's own leech and a ring's: the item type tells
                    second.add((i, lang))
                    if named(AX.english_names(whole, P, X)[0]) != name:
                        unnamed.setdefault(lang, set()).add(i)
    if os.environ.get("SHOW"):
        print(sorted(unnamed.get(lang, ())))
    print(f"{lang}: {tried:,} mods read right, {len(unnamed.get(lang, ()))} without an English name (loaded in {took:.2f} s)")
check(not unnamed, unnamed)
got = LN.words(DATA, "日本語").read('アイテムクラス: スタッフ\nレアリティ: レア\nX\nY\n--------\n{ プレフィックスモッド "アマナムによる\r\n" (ティア: 1) }\nダメージの45(40-50)%を追加混沌ダメージとして獲得する')[0]
check(got.endswith('{ Prefix Modifier "Amanamu\'s" (Tier: 1) }\nGain 45(40-50)% of Damage as Extra Chaos Damage'), ("the game's own file has a new line in that name", got))

# ---------------------------------------------------------------- items from a real Korean game: the mods' names, as the game there has them
KOREAN = open(os.path.join(ROOT, "tests", "real_korean.txt"), encoding="utf-8").read().strip("\n").split("\n=====\n")
ko = LN.words(DATA, "한국어")
got = [ko.read(AX.plain_copy(x)) for x in KOREAN]
check([re.findall(r'(?:Prefix|Suffix) Modifier "(.*?)"', t) for t, _m in got] ==
      [["Frostbitten", "Destructive", "Puncturing", "of the Unwavering", "of Sleet", "of Overpowering"],
       ["Shattering", "Frostbitten", "Destructive", "of Shocking", "of the Unwavering", "of the Prism"],
       ["Collector's", "Elevated", "of Runes", "of Knowledge"], [], ["Lethal", "Chilling", "of Snowbreathing", "of Enchanting"]], got)
check([t.split("\n")[0] for t, _m in got] == ["Item Class: " + x for x in ("Waystones", "Waystones", "Tablet", "Amulets", "Jewels")] and not any(m for _t, m in got), got)
check("Area has patches of Shocked Ground — Unscalable Value" in got[1][0] and "Monsters have +31(30-34)% to all Elemental Resistances" not in got[0][0], got[1])

# ---------------------------------------------------------------- what the lists of single lines get wrong: "reduced Pack Size", and "Area" for "Map" or the other way round
for i, cls, line, want in (("TowerPackSizeIncrease1", "서판", "지도 내 무리 규모 6(5-7)% 증가", "6(5-7)% increased Pack Size in Map"),
                           ("TowerAdditionalExile1", "서판", "지도에 탈주 유배자 추가 1명이 서식", "Map is inhabited by 1 additional Rogue Exile"),
                           ("MapAbyssalOverrun", "경로석", "지역이 심연으로 뒤덮임", "Area is overrun by the Abyssal")):
    side = {"prefix": "접두어", "suffix": "접미어"}[next(x[1] for x in ENGLISH if x[0] == i)]
    got = ko.read(f'아이템 종류: {cls}\n아이템 희귀도: 희귀\nX\nY\n--------\n아이템 레벨: 80\n--------\n{{ {side} 속성 부여 "{ko.names[i][0]}" (등급: 1) }}\n{line}')[0]
    check(got.endswith(want), (want, got))
# a mod nobody knows stays as it is, and it's told; a name nobody knows: the lists still know the line
got, missed = ko.read('아이템 종류: 반지\n아이템 희귀도: 희귀\nX\nY\n--------\n아이템 레벨: 80\n--------\n{ 접두어 속성 부여 "새로운" (등급: 1) }\n완전히 새로운 값 5 증가\n{ 접미어 속성 부여 "새로운" (등급: 1) }\n생명력 최대치 +15(10-19)')
check(missed == ["완전히 새로운 값 5 증가"] and "완전히 새로운 값 5 증가" in got and got.endswith("15(10-19) to maximum Life"), (got, missed))
# the help text under a mod's lines stays below them
got = ko.read('아이템 종류: 활\n아이템 희귀도: 희귀\nX\nY\n--------\n아이템 레벨: 80\n--------\n{ 접미어 속성 부여 "%s" (등급: 1) }\n%s\n(도움말)' % (ko.names["LifeLeechLocal2"][0], rolled(ko.names["LifeLeechLocal2"][1], 0)))[0]
check(got.split("\n")[-2:] == ["Leeches 6.0(6-6.9)% of Physical Damage as Life", "(도움말)"], ("on a weapon it's the weapon's own", got))
check(LM.load("/nowhere", "English") is None, "English needs none")
print(ok, "checks passed")
