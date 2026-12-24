"""Builds data/PoE2_bloodforged.json: the Bloodforged modifiers a Bloodmark (Bloodvial) can turn into, per base.

Game data (RePoE-style mods.json, domain "conquerors"): 70 suffixes, all level 65, weight 1 on the item tags they
can appear on (so every eligible one is equally likely). Each carries a faction tag; the Bloodvial picks the
faction (estimate from the item types each vial names and the mods each faction has):
  Komaki (weapons, quivers) -> conquerors_karui_mod      Eldra (armour)        -> conquerors_ezomyte_mod
  Rithva (amulets, rings)   -> conquerors_maraketh_mod   Sevira (amulets, belts) -> conquerors_vampire_mod

Usage: python tools/build_bloodforged.py   (POE2_DATA = folder with mods.json, mods_by_base.json, base_items.json)
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.environ.get("POE2_DATA", "/home/claude/data/poe2_1.0/data/")
VIALS = {"conquerors_karui_mod": "Bloodvial of Komaki", "conquerors_ezomyte_mod": "Bloodvial of Eldra",
         "conquerors_maraketh_mod": "Bloodvial of Rithva", "conquerors_vampire_mod": "Bloodvial of Sevira"}


FIX_TEXT = {"ConquerorsAmuletOpeningStrikeLeech1": "Opening Blows Leech 30% of Physical Attack Damage as Life",
            "ConquerorsBeltMagebloodLegacy1": "Legacy of Mage's Legacy"}


def clean(t):
    t = re.sub(r"\[([^\]|]+)\|([^\]]+)\]", r"\2", re.sub(r"\[([^\]|]+)\]", r"\1", t or ""))
    t = re.sub(r"-\((\d+)-(\d+)\)", lambda m: "(-%s--%s)" % (max(int(m[1]), int(m[2])), min(int(m[1]), int(m[2]))), t)
    return t.replace("&lt;", "<").replace("&gt;", ">").replace("\n", " / ")


def main():
    mods = json.load(open(D + "mods.json"))
    mbb = json.load(open(D + "mods_by_base.json"))
    bases = json.load(open(D + "base_items.json"))
    pool = json.load(open(os.path.join(ROOT, "data", "PoE2_mod_pool.json")))
    souls = json.load(open(os.path.join(ROOT, "data", "PoE2_mod_extra.json"), encoding="utf-8"))["desecrated_pools"]
    blood = {mid: m for mid, m in mods.items() if m.get("domain") == "conquerors" and m.get("generation_type") == "suffix"
             and m.get("text")}
    names = {mid: [m.get("name") or "", clean(m["text"])] for mid, m in blood.items()}
    # the export's text has placeholders poe2db fills in (poe2db.tw/Bloodmarks, read 2026-12-19)
    for mid, t in FIX_TEXT.items():
        if mid in names:
            names[mid][1] = t
    keys, pools, by_base = {}, {}, {}
    for cls, blist in pool["bases"].items():
        want = {b[0] for b in blist}
        # a stat is saved by its name: one that another stat of this item type has gets "blood:" in front
        taken = {m[0] for pools_ in (pool["pools"].get(cls, {}), souls.get(cls, {})) for p in pools_.values() for m in p["suffix"]}
        per = {}
        for ts, v in mbb.get(cls, {}).items():
            rel = {bases[x]["name"] for x in v["bases"] if bases.get(x, {}).get("release_state") == "released"} & want
            if not rel:
                continue
            tags = set(ts.split(","))
            rows = []
            for mid, m in blood.items():
                w = next((sw["weight"] for sw in m.get("spawn_weights", []) if sw["tag"] in tags), 0)
                if w > 0:
                    facs = [t for t in m.get("implicit_tags", []) if t in VIALS]
                    name = m.get("type") or mid
                    rows.append(["blood:" + name if name in taken else name, mid, m["required_level"], w, m.get("groups") or [mid], facs])
            if not rows:
                continue
            s = json.dumps(sorted(rows), sort_keys=True)
            if s not in keys:
                keys[s] = str(len(keys))
                pools[keys[s]] = sorted(rows)
            for n in rel:
                per[n] = keys[s]
        if per:
            by_base[cls] = per
    out = {"source": "game data (mods.json, domain conquerors)", "vials": VIALS, "names": names, "pools": pools,
           "bases": by_base}
    path = os.path.join(ROOT, "data", "PoE2_bloodforged.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    print("mods", len(names), "pools", len(pools), "item types", sorted(by_base), os.path.getsize(path), "bytes")


if __name__ == "__main__":
    main()
