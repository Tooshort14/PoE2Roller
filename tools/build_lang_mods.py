"""data/PoE2_game_mods.json: every mod the app knows as the game writes it in its nine other languages (its name and its lines), the names of the item
types, and those of the bases, uniques and essences where the word lists (tools/build_lang.py, run that first) have none (poe2_lang_mods.py reads it).

    python tools/build_lang_mods.py          (tools/rebuild_data.py runs it, too)

From the same export of the game files as the mods themselves: mods.json, item_classes.json, base_items.json and uniques.json, in English in POE2_DATA and
in the other languages in a folder each below it."""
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
import poe2_lang_mods as LM

GAME = os.environ.get("POE2_DATA", os.path.join(ROOT, "game_data", "data", ""))
FOLDERS = {"Deutsch": "German", "Français": "French", "Español": "Spanish", "Português": "Portuguese", "Русский": "Russian", "日本語": "Japanese",
           "한국어": "Korean", "繁體中文": "Traditional Chinese", "ไทย": "Thai"}


def load(folder, name):
    with open(os.path.join(GAME, folder, name), encoding="utf-8") as f:
        return json.load(f)


def names(text):
    """'<if:MS>{Gesunder}<elif:FS>{Gesunde}' -> 'Gesunder|Gesunde': in some languages a mod's name goes with the item's gender."""
    forms = re.findall(r"<(?:el)?if:\w+>\{([^}]*)\}", text or "") or [re.sub(r"<[^>]*>\{([^}]*)\}", r"\1", text or "")]
    return "|".join(dict.fromkeys(x.strip() for x in forms))


def lines(text):
    """'[Physical|물리] 피해 (1-2)~(4-5) 추가' -> without the marks, and with "-(10-8)%" as an item shows it: "(-10--8)%"."""
    text = " / ".join(x.strip() for x in re.sub(r"\[(?:[^\]|]*\|)?([^\]]*)\]", r"\1", text or "").split("\n"))
    return re.sub(r"-\((\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)\)", r"(-\1--\2)", text)


def app_ids():
    """({mod id: "prefix", "suffix", "implicit" or ""} of the mods the app knows, all English mods): what can roll, runes, waystones and tablets, Vaal
    Orbs, essences, and what the bases bring themselves."""
    extra, pool, english = AX.ModExtra(), AX.ModPool(), load("", "mods.json")
    ids = set(extra.names) | set(pool.rune_names) | {r["id"] for rows in extra.maps.values() for r in rows}

    def inside(x):
        for v in (list(x) + list(x.values()) if isinstance(x, dict) else x if isinstance(x, list) else ()):
            if isinstance(v, str) and v in english:
                ids.add(v)
            inside(v)
    for name in ("PoE2_corruption.json", "PoE2_essences.json"):
        with open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
            inside(json.load(f))
    gone = [i for i in ids if i not in english]
    if gone:
        sys.exit(f"{len(gone)} mods of the app aren't in the export, like {gone[:3]}: rebuild the other data first.")
    bases = {b for types in pool.data.values() for b in types}
    own = {i for b in load("", "base_items.json").values() if b.get("name") in bases for i in b.get("implicits") or () if i in english} - ids
    kind = lambda i: "implicit" if i in own else english[i]["generation_type"] if english[i]["generation_type"] in ("prefix", "suffix") else ""
    return {i: kind(i) for i in sorted(ids | own) if english[i]["text"]}, english


def things():
    """What else the app calls by its name: bases, uniques and essences, in English."""
    with open(os.path.join(ROOT, "data", "PoE2_essences.json"), encoding="utf-8") as f:
        essences = set(json.load(f)["essences"])
    return essences | {b for types in AX.ModPool().data.values() for b in types} | {v["name"] for v in load("", "uniques.json").values()}


def missing(lang, folder, wanted):
    """{name in this language: in English} of the things that the word lists don't have, or have under an older name ("The Immortan"): the app's other data
    is from the same files as these. A name that two things share is none."""
    lists, found = LN.words(os.path.join(ROOT, "data"), lang).d["items"], {}
    for name in ("base_items.json", "uniques.json"):
        here = load(folder, name)
        for i, v in load("", name).items():
            if v.get("name") and i in here and here[i].get("name"):
                found.setdefault(names(here[i]["name"]), set()).add(v["name"])
    return {k: min(v) for k, v in sorted(found.items()) if len(v) == 1 and v <= wanted and lists.get(k) != min(v)}


def main():
    ids, english = app_ids()
    wanted = things()
    pack = lambda d: base64.b64encode(zlib.compress(json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9)).decode()
    types = {k: v["name"] for k, v in load("", "item_classes.json").items()}
    out = {"about": "The names and lines of mods and the item types in the game's other languages, from the RePoE export of the game files "
                    "(github.com/repoe-fork/poe2). Made by tools/build_lang_mods.py.",
           "English": pack([[i, kind, names(english[i]["name"]) if kind != "implicit" else "", lines(english[i]["text"])] for i, kind in ids.items()])}
    for lang, folder in FOLDERS.items():
        mods, by = load(folder, "mods.json"), {}
        for k, v in load(folder, "item_classes.json").items():
            if v["name"] and types.get(k):
                by.setdefault(v["name"], []).append(types[k])
        more = missing(lang, folder, wanted)
        out[lang] = pack({"types": {k: v[0] for k, v in by.items() if len(set(v)) == 1}, "items": more, "mods": [[names(mods[i]["name"]) if ids[i] != "implicit" else "", lines(mods[i]["text"])] for i in ids]})
        print(f"{lang}: {len(ids):,} mods, {len(by)} item types, {len(more)} names that the word lists don't have")
    with open(os.path.join(ROOT, "data", LM.FILE), "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=0)
        f.write("\n")


if __name__ == "__main__":
    main()
