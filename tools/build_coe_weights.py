"""Builds data/PoE2_mod_weights.json: estimated roll weights per game mod, from Craft of Exile's PoE2 data.

PoE2's game files only say whether a mod can roll (weight 1/0). Craft of Exile publishes community estimates of
the real weights (from recombinator tests and trade listings). This matches every tier they list to the game mod
with the same affix, mod groups and level (value ranges break ties), per item type.

Usage: python tools/build_coe_weights.py path/to/poec_data.json path/to/repoe/mods.json
Item types where Craft of Exile has no estimate (placeholder weight 1) are left out, so the app keeps treating
their tiers as equally likely there.
"""
import json
import os
import re
import sys
import time
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "PoE2_mod_weights.json")

# app item type -> {base group (as in PoE2_mod_pool.json, without " · Runeforged"): Craft of Exile item type}
ATTR = {"Armour (Str)": "STR", "Evasion (Dex)": "DEX", "Energy Shield (Int)": "INT", "Armour/Evasion (Str/Dex)": "STR/DEX",
        "Armour/ES (Str/Int)": "STR/INT", "Evasion/ES (Dex/Int)": "DEX/INT"}


def coe_types(cls, group):
    """Craft of Exile item types to read for one of the app's base groups, best first."""
    g = group.split(" · ")[0]
    if cls in ("Body Armours", "Boots", "Gloves", "Helmets"):
        word = {"Body Armours": "Body Armour", "Boots": "Boots", "Gloves": "Gloves", "Helmets": "Helmet"}[cls]
        if g in ATTR:
            return [f"{word} ({ATTR[g]})"]
        return [f"{word} (STR/DEX)", f"{word} (STR/INT)", f"{word} (DEX/INT)"]        # all three attributes
    if cls == "Shields":
        return [f"Shield ({ATTR.get(g, 'STR')})", "Shield (STR)"]
    # 1.0 split Shields: Tower = Str, Crest = Str/Int, Targe = Str/Dex (Craft of Exile still has Shield types)
    if cls in ("Tower Shields", "Crest Shields", "Targes"):
        a = {"Tower Shields": "STR", "Crest Shields": "STR/INT", "Targes": "STR/DEX"}[cls]
        return [f"Shield ({a})", "Shield (STR)"]
    if cls == "Bucklers":
        return ["Shield (DEX)", "Shield (STR/DEX)"]
    if cls in ("Wands", "Staves"):
        word = "Wand" if cls == "Wands" else "Staff"
        el = g.split(" ")[0] if g.endswith("spells") else None
        return ([f"{el} {word}"] if el else []) + [word]
    if cls == "Jewels":
        for gem in ("Ruby", "Emerald", "Sapphire"):
            if gem in g:
                return [gem]
        return []
    simple = {"Amulets": "Amulet", "Belts": "Belt", "Rings": "Ring", "Bows": "Bow", "Charms": "Charm",
              "Crossbows": "Crossbow", "Foci": "Focus", "Life Flasks": "Life Flask", "Mana Flasks": "Mana Flask",
              "One Hand Maces": "One Hand Mace", "Quarterstaves": "Warstaff", "Quivers": "Quiver",
              "Sceptres": "Sceptre", "Spears": "Spear", "Talismans": "Talisman", "Two Hand Maces": "Two Hand Mace",
              "Claws": "Claw", "Daggers": "Dagger", "Flails": "Flail", "One Hand Axes": "One Hand Axe",
              "One Hand Swords": "One Hand Sword", "Two Hand Axes": "Two Hand Axe", "Two Hand Swords": "Two Hand Sword"}
    return [simple[cls]] if cls in simple else []


def load_coe(path):
    t = open(path, encoding="utf-8").read()
    return json.loads(t[t.index("{"):].rstrip().rstrip(";"))


def ranges(text):
    return [(int(a), int(b)) if b else (int(a), int(a))
            for a, b in re.findall(r"\(?(-?\d+)(?:-(-?\d+))?\)?", re.sub(r"(\d)\.\d+", r"\1", text or ""))]


def main(coe_path, mods_path):
    coe = load_coe(coe_path)
    mods = json.load(open(mods_path, encoding="utf-8"))
    pool = json.load(open(os.path.join(ROOT, "data", "PoE2_mod_pool.json"), encoding="utf-8"))
    base_name = {b["id_base"]: b["name_base"] for b in coe["bases"]["seq"]}
    cmods = {m["id_modifier"]: m for m in coe["modifiers"]["seq"]}

    # game mods by (affix, groups, level)
    index = defaultdict(list)
    for mid, m in mods.items():
        if m.get("domain") in ("item", "misc") and m.get("generation_type") in ("prefix", "suffix"):
            key = (m["generation_type"], frozenset(m.get("groups") or []), int(m["required_level"]))
            index[key].append(mid)

    weights = defaultdict(dict)              # coe item type -> {game mod id: weight}
    stats = {"tiers": 0, "matched": 0, "ambiguous": 0, "unmatched": 0}
    for cid, per_base in coe["tiers"].items():
        cm = cmods.get(cid)
        if not cm or cm["affix"] not in ("prefix", "suffix") or cm["id_mgroup"] != "1":
            continue
        groups = frozenset(json.loads(cm["modgroups"] or "[]"))
        for bid, tiers in per_base.items():
            bname = base_name.get(bid)
            if not bname:
                continue
            for t in tiers:
                w = int(t["weighting"])
                if w <= 1:                   # placeholder: no estimate for this item type
                    continue
                stats["tiers"] += 1
                cands = index.get((cm["affix"], groups, int(t["ilvl"])), [])
                if len(cands) > 1:            # same groups and level: compare value ranges
                    want = [tuple(v) for v in json.loads(t["nvalues"] or "[]") if isinstance(v, list)]
                    exact = [c for c in cands if [tuple(r) for r in ranges(mods[c].get("text"))][:len(want)] == want]
                    if exact:
                        cands = exact
                if not cands:
                    stats["unmatched"] += 1
                    continue
                if len(cands) > 1:
                    stats["ambiguous"] += 1
                stats["matched"] += 1
                for c in cands:
                    weights[bname][c] = w

    # per app item type and base group: which Craft of Exile type to use
    plan = {}
    for cls, blist in pool["bases"].items():
        groups = {}
        for _name, g, _lvl, _key in blist:
            for t in coe_types(cls, g):
                if t in weights:
                    groups[g] = t
                    break
        if groups:
            plan[cls] = groups
    # extra item types from the Craft of Exile beta (keyed by game mod id), where the main site has none
    extra = os.environ.get("COE_BETA_EXTRA")
    if extra and os.path.exists(extra):
        bx = json.load(open(extra, encoding="utf-8"))
        for i, name in enumerate(bx["names"]):
            table = {k: int(r.split(",")[i]) for k, r in zip(bx["keys"], bx["w"]) if int(r.split(",")[i]) > 1}
            if table:
                weights["beta: " + name] = table
                plan[name] = {g: "beta: " + name for _n, g, _l, _k in pool["bases"].get(name, [])}
        print("beta item types added:", bx["names"])
    out = {"source": "Craft of Exile community estimates (craftofexile.com), imported "
                     + time.strftime("%Y-%m-%d"),
           "note": "Estimated weights: PoE2's game files do not hold real ones. Local use only until the owner "
                   "of Craft of Exile agrees to redistribution.",
           "plan": plan, "weights": weights}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    print(stats, "| item types with weights:", len(weights), "| app types covered:", len(plan),
          "|", os.path.getsize(OUT), "bytes")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
