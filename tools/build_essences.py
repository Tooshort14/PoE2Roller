"""Build data/PoE2_essences.json: what every essence and alloy adds, per item type, as game mod ids.

Input: data/PoE2_essences_raw.json (poe2db's per-class tables, fetched 2026-12-18; the two 1.0.1 essences 2026-12-23) and the RePoE mods.json
(POE2_DATA, default /home/claude/data/repoe2/data). Each table row ("Body Armours", "+(100—119) to maximum Life",
"Prefix", level) is matched to a game mod by its text and side: first among the item type's normal pool (so the
mod's family and groups are the ones the simulator uses), then among every item mod (essence-only mods).

Output:
  {"essences": {name: {"tier": "Lesser"|"Normal"|"Greater"|"Perfect"|"Special"|"Alloy",
                       "on": "magic"|"rare",          # magic -> rare (adds), or rare (removes one, adds)
                       "classes": {cls: [[side, mod id, family, level, groups, text, in_pool], ...]}}},
   "unmatched": [[name, cls, text], ...]}
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.environ.get("POE2_DATA", "/home/claude/data/repoe2/data")


def norm(t):
    t = re.sub(r"\[([^|\]]*)\|([^\]]*)\]", r"\2", t)
    t = re.sub(r"\[([^\]]*)\]", r"\1", t)
    t = t.replace("—", "-").replace("–", "-").replace(" | ", "\n")
    t = re.sub(r"^bears the ", "", t.strip().lower())
    return re.sub(r"\s+", "", t)


def tier_of(name):
    for k in ("Lesser", "Greater", "Perfect"):
        if name.startswith(k + " "):
            return k
    if name.endswith("Alloy"):
        return "Alloy"
    if name.startswith("Essence of"):
        return "Normal"
    return "Special"


UPGRADE = "Upgrades a Magic item to a Rare item, adding a guaranteed modifier"
REPLACE = "Removes a random modifier and augments a Rare item with a new guaranteed modifier"
BREACH = "Removes a random modifier and augments a Rare item with a new guaranteed Fractured Crafted modifier"

SPECIAL = {"Essence of Hysteria", "Essence of Delirium", "Essence of Horror", "Essence of Insanity",
           "Essence of the Abyss", "Essence of the Breach", "Essence of the Sanguar", "Bloodbound Essence"}


def main():
    raw = json.load(open(os.path.join(ROOT, "data", "PoE2_essences_raw.json"), encoding="utf-8"))
    pool = json.load(open(os.path.join(ROOT, "data", "PoE2_mod_pool.json"), encoding="utf-8"))
    mods = json.load(open(os.path.join(DATA, "mods.json"), encoding="utf-8"))
    # text index of every item mod: (side, text) -> ids
    by_text = {}
    for mid, m in mods.items():
        if m.get("domain") not in ("item", "misc") or not m.get("text"):
            continue
        side = m.get("generation_type")
        if side not in ("prefix", "suffix"):
            continue
        by_text.setdefault((side, norm(m["text"])), []).append(mid)
    out, unmatched = {}, []
    rows = [(e["n"], e["r"]) for e in raw["ess"]] + [(a["n"], a["rows"]) for a in raw["alloy"]]
    for page, rs in rows:
        name = page.replace("_", " ").replace("Runebinders", "Runebinder's").replace("Runefathers", "Runefather's")
        tier = "Special" if name in SPECIAL else tier_of(name)
        on = "rare" if tier in ("Perfect", "Special", "Alloy") else "magic"
        # the item's own effect line (checked on poe2db for all 95 essences and alloys, 2026-12-18)
        effect = (UPGRADE if on == "magic" else
                  BREACH if name == "Essence of the Breach" else REPLACE)
        entry = out.setdefault(name, {"tier": tier, "on": on, "effect": effect, "classes": {}})
        for cls, text0, side, lvl in rs:
          side = side.lower()
          alts = [text0]
          m3 = re.match(r"^(.*?)(Strength), (Dexterity) or (Intelligence)$", text0)
          if m3:
              alts = [m3.group(1) + a for a in m3.group(2, 3, 4)]
          for text in alts:
            key = (side, norm(text))
            # the item type's pool: any base of that class
            hit = None
            for k, p in pool["pools"].get(cls, {}).items():
                for m in p.get(side, []):
                    if m[1] in by_text.get(key, ()):
                        hit = [side, m[1], m[0], m[2], m[4], text, True]
                        break
                if hit:
                    break
            if not hit:
                ids = by_text.get(key, [])
                if ids:
                    mid = sorted(ids, key=lambda i: (not i.startswith("Essence"), i))[0]
                    m = mods[mid]
                    hit = [side, mid, m.get("type") or (m.get("groups") or [mid])[0], m.get("required_level", 0),
                           m.get("groups") or [], text, False]
            if hit:
                if len(alts) > 1:
                    hit.append("one of %d" % len(alts))
                entry["classes"].setdefault(cls, []).append(hit)
            else:
                unmatched.append([name, cls, text])
    res = {"essences": out, "unmatched": unmatched,
           "source": "poe2db.tw per-class tables (2026-12-18, 1.0.1's two essences 2026-12-23) + RePoE mods.json"}
    path = os.path.join(ROOT, "data", "PoE2_essences.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, separators=(",", ":"))
    n = sum(len(v) for e in out.values() for v in e["classes"].values())
    print(f"{len(out)} essences/alloys, {n} class rows matched, {len(unmatched)} unmatched -> {path}")
    for u in unmatched[:30]:
        print("  unmatched:", u)


if __name__ == "__main__":
    sys.exit(main())
