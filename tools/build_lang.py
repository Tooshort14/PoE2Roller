"""data/PoE2_game_words.json: what the game writes on a copied item in its other languages, and the same in English (poe2_lang.py reads it).

    python tools/build_lang.py FOLDER

FOLDER: the language files of Exiled Exchange 2 (MIT, Copyright (c) 2020 Alexander Drozdov; taken from the game's own files):
https://github.com/Kvan7/Exiled-Exchange-2/tree/master/renderer/public/data/<code>/, saved as <code>.js (client_strings.js),
<code>.stats.ndjson and <code>.items.ndjson, for en and every code in LANGS. Do it again after a game patch that adds stats or items."""
import base64
import json
import os
import re
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import poe2_affixes as AX
import poe2_lang as LN

LANGS = {"de": "Deutsch", "fr": "Français", "es": "Español", "pt": "Português", "ru": "Русский", "ja": "日本語", "ko": "한국어",
         "cmn-Hant": "繁體中文", "th": "ไทย"}
LABELS = ("ITEM_CLASS", "RARITY", "ITEM_LEVEL", "STACK_SIZE", "QUALITY", "SOCKETS", "REQUIRES", "WAYSTONE_TIER", "WAYSTONE_REVIVES",
          "WAYSTONE_PACK_SIZE", "WAYSTONE_MAGIC_MONSTERS", "WAYSTONE_RARE_MONSTERS", "WAYSTONE_DROP_CHANCE", "WAYSTONE_RARITY",
          "WAYSTONE_MONSTER_RARITY", "WAYSTONE_EFFECTIVENESS", "ARMOUR", "EVASION", "ENERGY_SHIELD", "PHYSICAL_DAMAGE", "CRIT_CHANCE",
          "ATTACK_SPEED")
LINES = ("CORRUPTED", "DOUBLE_CORRUPTED", "MIRRORED", "SANCTIFIED", "UNMODIFIABLE", "FRACTURED_ITEM")
RARITIES = ("NORMAL", "MAGIC", "RARE", "UNIQUE", "CURRENCY", "GEM")
KINDS = ("PREFIX", "SUFFIX", "IMPLICIT", "ENCHANT", "CORRUPTED", "UNIQUE", "VAAL_UNIQUE")
FLAGS = ("FRACTURED", "DESECRATED", "CRAFTED")
# the words behind a mod's name, "{ ... — Life, Attack }", and three more in Korean from a player's items (25 Dec 2026)
TAGS = ("LIFE", "MANA", "ARMOUR", "EVASION", "ENERGY_SHIELD", "PHYSICAL", "FIRE", "COLD", "LIGHTNING", "CHAOS", "ATTACK", "CASTER", "SPEED", "ATTRIBUTE", "MINION")
MORE_TAGS = {"ko": {"피해": "Damage", "원소": "Elemental", "상태 이상": "Ailment"}}
CLASS = {"Currency": "Stackable Currency", "SoulCore": "Augment", "Omen": "Omen", "Map": "Waystones", "TowerAugment": "Tablet",
         "Flask": "Life Flasks", "Charm": "Charms", "Relic": "Relics"}


def strings(path):
    """{name: text} of a client_strings.js; the patterns stay as they are written."""
    out = {}
    with open(path, encoding="utf-8") as f:
        for name, text, rx in re.findall(r"^  (\w+): (?:'((?:[^'\\]|\\.)*)'|/(.*)/),?$", f.read(), re.M):
            out[name] = text.replace("\\'", "'") if text else rx
    return out


def rows(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def stats(path):
    """{(ref, id): {(negate, value, how many of those before it): text}}"""
    out = {}
    for e in rows(path):
        for s in e.get("stats", [e]):
            if set((s.get("trade") or {}).get("ids") or {"x": 1}) != {"pseudo"}:
                got = out.setdefault((s["ref"], s.get("id")), {})
                for m in s["matchers"]:
                    if "oils" not in m:
                        which = (bool(m.get("negate")), m.get("value"))
                        got[which + (sum(1 for k in got if k[:2] == which),)] = m["string"]
    return out


def main(folder):
    path = lambda code, what: os.path.join(folder, code + what)
    en, en_words = stats(path("en", ".stats.ndjson")), strings(path("en", ".js"))
    pool = AX.ModPool()
    classes = {b: c for c in pool.data for b in pool.data[c]}
    for i in rows(path("en", ".items.ndjson")):
        cat = CLASS.get((i.get("craftable") or {}).get("category"))
        if cat and i.get("refName"):
            classes.setdefault(i["refName"], cat)
    ours = {LN.key(p) for v in AX.ModExtra().names.values() for p in v[1].split(" / ")}
    out = {"classes": classes}
    for code, name in LANGS.items():
        w, found = strings(path(code, ".js")), {}             # found: {the game's words: [every English line they stand for]}
        for k, texts in stats(path(code, ".stats.ndjson")).items():
            for which, text in texts.items():
                there = [v for x, v in en.get(k, {}).items() if x[:2] == which[:2]]
                eng = en.get(k, {}).get(which)
                if len(there) != sum(1 for x in texts if x[:2] == which[:2]):  # another number of wordings: the one the app knows, if that's sure
                    known = [v for v in there if all(LN.key(y) in ours for y in v.split("\n"))]
                    eng = known[0] if len(known) == 1 else None
                if eng is None:
                    continue
                a, b = [x.strip() for x in text.split("\n")], [x.strip() for x in eng.split("\n")]
                if len(a) == 1 < len(b) and text.count("#") == eng.count("#"):
                    found.setdefault(a[0], []).append("\n".join(b))
                elif len(a) == len(b):                         # a stat of two lines is two lines on the item, too
                    for x, y in zip(a, b):
                        if x and x.count("#") == y.count("#"):
                            found.setdefault(x, []).append(y)
        words, weapon = {}, {}
        for x, all_ in found.items():                        # the same words for two stats: the one that gear has, or both, by the item type
            mine = list(dict.fromkeys(y for y in all_ if all(LN.key(z) in ours for z in y.split("\n")))) or all_[:1]
            on_weapons = [y for y in mine if len({LN.key(z) for z in mine}) > 1 and y.startswith(("Leeches", "Causes"))]
            words[x] = next((y for y in mine if y not in on_weapons), mine[0])
            if on_weapons:
                weapon[x] = on_weapons[0]
        seen = {LN.key(z) for d in (words, weapon) for y in d.values() for z in y.split("\n")}
        tier = re.search(r"\\\((.*?)\(\?<tier>", w["MODIFIER_LINE"]).group(1)
        named = {}
        for i in rows(path(code, ".items.ndjson")):
            if i.get("name") and i.get("refName") and i["namespace"] in ("ITEM", "UNIQUE"):
                named.setdefault(i["name"], set()).add(i["refName"])
        items = {n: next(iter(refs)) for n, refs in named.items() if len(refs) == 1}
        # one name for two bases ("Zapatos afilados"): which one isn't known, but the item type is
        twins = {n: classes[min(refs)] for n, refs in named.items() if len(refs) > 1 and len({classes.get(r) for r in refs}) == 1 and min(refs) in classes}
        kinds = {w[f"{k}_MODIFIER"].replace(" : «", "").strip(): k for k in KINDS if w.get(f"{k}_MODIFIER")}
        out[name] = {"stats": words, "weapon": weapon, "items": items, "twins": twins, "tier": tier, "top": {w[k].strip(): en_words[k].strip() for k in LABELS[:2]},
                     "labels": {w[k].strip(): en_words[k].strip() for k in LABELS[2:] if w.get(k)},
                     "lines": {w[k].strip(): en_words[k].strip() for k in LINES if w.get(k)}, "unidentified": w["UNIDENTIFIED"].split("(?:")[0].strip("^"),
                     "rarity": {w["RARITY_" + r]: {"CURRENCY": "Currency", "GEM": "Gem"}.get(r, r.capitalize()) for r in RARITIES},
                     "kinds": {k: en_words[f"{v}_MODIFIER"] for k, v in kinds.items()},
                     "flags": {w[f"{k}_MODIFIER"].rstrip(":").strip(): en_words[f"{k}_MODIFIER"] for k in FLAGS if w.get(f"{k}_MODIFIER")},
                     "tags": {**{w[k + "_TAG"]: en_words[k + "_TAG"] for k in TAGS if w.get(k + "_TAG")}, **MORE_TAGS.get(code, {})},
                     "fixed": w["UNSCALABLE_VALUE"].strip()}
        print(f"{name}: {len(words):,} lines, {len(items):,} items; {len(ours - seen)} of the app's {len(ours)} stat lines aren't in it")
    about = ("The words come from Exiled Exchange 2 (https://github.com/Kvan7/Exiled-Exchange-2), MIT License, Copyright (c) 2020 Alexander Drozdov.")
    pack = lambda d: base64.b64encode(zlib.compress(json.dumps(d, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8"), 9)).decode()
    target = os.path.join(ROOT, "data", LN.FILE)
    with open(target, "w", encoding="utf-8", newline="\n") as f:        # .json: the updater of every version so far takes those along
        json.dump(dict({"about": about, "license": open(os.path.join(folder, "LICENSE"), encoding="utf-8").read()}, **{k: pack(d) for k, d in out.items()}),
                  f, ensure_ascii=False, indent=0)
    print(f"{os.path.getsize(target) / 1024:,.0f} KB")


if __name__ == "__main__":
    main(sys.argv[1])
