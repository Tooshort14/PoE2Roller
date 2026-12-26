"""data/PoE2_game_mods.json: every mod the app knows as the game writes it in its nine other languages (its name and its lines), and the names of
the item types (poe2_lang_mods.py reads it).

    python tools/build_lang_mods.py          (tools/rebuild_data.py runs it, too)

From the same export of the game files as the mods themselves: mods.json and item_classes.json, in English in POE2_DATA and in the other languages in
a folder each below it."""
import base64
import json
import os
import re
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import poe2_affixes as AX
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
    text = re.sub(r"\[(?:[^\]|]*\|)?([^\]]*)\]", r"\1", text or "").replace("\n", " / ")
    return re.sub(r"-\((\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)\)", r"(-\1--\2)", text)


def side(mod):
    return mod["generation_type"] if mod["generation_type"] in ("prefix", "suffix") else ""


def app_ids():
    """The mods the app knows: what can roll, runes, waystones and tablets, Vaal Orbs and essences."""
    extra, english = AX.ModExtra(), load("", "mods.json")
    ids = set(extra.names) | set(AX.ModPool().rune_names) | {r["id"] for rows in extra.maps.values() for r in rows}

    def inside(x):
        for v in (list(x) + list(x.values()) if isinstance(x, dict) else x if isinstance(x, list) else ()):
            if isinstance(v, str) and v in english:
                ids.add(v)
            inside(v)
    for name in ("PoE2_corruption.json", "PoE2_essences.json"):
        with open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
            inside(json.load(f))
    return sorted(i for i in ids if i not in english or english[i]["text"]), english


def main():
    ids, english = app_ids()
    pack = lambda d: base64.b64encode(zlib.compress(json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9)).decode()
    gone = [i for i in ids if i not in english]
    if gone:
        sys.exit(f"{len(gone)} mods of the app aren't in the export, like {gone[:3]}: rebuild the other data first.")
    types = {k: v["name"] for k, v in load("", "item_classes.json").items()}
    out = {"about": "The names and lines of mods and the item types in the game's other languages, from the RePoE export of the game files "
                    "(github.com/repoe-fork/poe2). Made by tools/build_lang_mods.py.",
           "English": pack([[i, side(english[i]), names(english[i]["name"]), lines(english[i]["text"])] for i in ids])}
    for lang, folder in FOLDERS.items():
        mods, by = load(folder, "mods.json"), {}
        for k, v in load(folder, "item_classes.json").items():
            if v["name"] and types.get(k):
                by.setdefault(v["name"], []).append(types[k])
        out[lang] = pack({"types": {k: v[0] for k, v in by.items() if len(set(v)) == 1}, "mods": [[names(mods[i]["name"]), lines(mods[i]["text"])] for i in ids]})
        print(f"{lang}: {len(ids):,} mods, {len(by)} item types")
    with open(os.path.join(ROOT, "data", LM.FILE), "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=0)
        f.write("\n")


if __name__ == "__main__":
    main()
