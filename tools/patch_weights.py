"""Puts drop-rate changes that GGG announced in patch notes into data/PoE2_mod_weights.json.

    python tools/patch_weights.py        (tools/rebuild_data.py runs it too)

Craft of Exile's weights are community estimates of the game before the patch. When GGG says a mod appears "50% more often",
its estimated weight is multiplied by 1.5. Each patch is put in once ("patches" in the file lists them) and only into weights
that were imported before it: a newer Craft of Exile file should already have the change, so check that by hand. (The day is
the day we imported their file: they may have changed it earlier or not at all.)
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "data", "PoE2_mod_weights.json")
# game version, the day it came out, and (Craft of Exile's item types, the game's mod ids, times)
PATCHES = [
    # "roughly 50% more often", "25% more often", "20% less often" (GGG's 1.0.1 patch notes, Item Changes)
    ("1.0.1", "2026-12-23", [(("Ring",), r"(Fire|Cold|Lightning|Chaos)DamagePercent\d+", 1.5),
                             (("Ring", "Amulet"), r"(CastSpeedJewellery|IncreasedCastSpeed)\d+", 1.25),
                             (("Ring", "Amulet"), r"LifeRegeneration\d+_*", 0.8)]),
]


def apply(raw):
    """Changes `raw` (the loaded weights file) and returns the versions that were put in."""
    done, new = raw.get("patches", []), []
    imported = re.search(r"imported (\d{4}-\d\d-\d\d)", raw["source"])[1]
    for version, day, changes in PATCHES:
        if version in done:
            continue
        if imported > day:
            print(f"Not put in: {version}. The weights are from {imported}, after the patch. Check that they have its changes.")
            continue
        for types, ids, times in changes:
            for t in types:
                table = raw["weights"].get(t, {})
                for mod in table:
                    if re.fullmatch(ids, mod):
                        table[mod] = round(table[mod] * times)
        raw["source"] += f", with the drop-rate changes of patch {version} from GGG's notes"
        new.append(version)
    if new:
        raw["patches"] = done + new
    return new


def main():
    with open(PATH, encoding="utf-8") as f:
        raw = json.load(f)
    new = apply(raw)
    if new:
        with open(PATH, "w", encoding="utf-8") as f:
            json.dump(raw, f, separators=(",", ":"))
    print("Drop-rate changes put in:", ", ".join(new) or "none", "| in the file:", ", ".join(raw.get("patches", [])) or "none")


if __name__ == "__main__":
    main()
