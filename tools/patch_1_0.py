"""Bring the 0.5.5 mod data in line with the PoE2 1.0 patch notes (8 December 2026) until a 1.0 game-data
export exists. Run once: python tools/patch_1_0.py  (it refuses to run twice).

Only changes the notes state outright are applied. Where the notes give a Tier 1 range but not the lower
tiers, T2 is scaled from T1 the way it was before (an estimate). When the 1.0 game files are exported,
rebuild the data with build_mod_pool.py / tiers.py / build_mod_extra.py instead and drop this script.

Needs the raw 0.5.5 export in /home/claude/data/poe2/data/mods.json (for names and texts of lower tiers)."""
import csv, json, os, re, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DATA = os.path.join(ROOT, "data")
RAW = "/home/claude/data/poe2/data/mods.json"
STAMP = "1.0 overlay (patch notes 2026-12-08)"


def clean(t):
    return re.sub(r"\[([^\]|]+)\|([^\]]+)\]", r"\2", re.sub(r"\[([^\]|]+)\]", r"\1", t or "")).replace("\n", " / ")


mods = json.load(open(RAW, encoding="utf-8"))
pool = json.load(open(os.path.join(DATA, "PoE2_mod_pool.json"), encoding="utf-8"))
extra = json.load(open(os.path.join(DATA, "PoE2_mod_extra.json"), encoding="utf-8"))
csv_path = os.path.join(DATA, "PoE2_T1_T2_affixes.csv")
rows = list(csv.DictReader(open(csv_path, encoding="utf-8")))
fields = list(rows[0])
if pool.get("patch") == STAMP:
    sys.exit("Already applied.")
log = []
text_of = {}                       # mod id -> 1.0 text where it changed


def entries(cls, side=None):
    for key, p in pool["pools"].get(cls, {}).items():
        for s in (side,) if side else ("prefix", "suffix"):
            yield key, s, p.get(s, [])


def ladder(cls, side, fam):
    for _, _, lst in entries(cls, side):
        ent = [m for m in lst if m[0] == fam]
        if ent:
            return [m[1] for m in sorted(ent, key=lambda m: -m[2])]
    return []


def remove_ids(cls, ids, why):
    n = 0
    for key, s, lst in entries(cls):
        keep = [m for m in lst if m[1] not in ids]
        n += len(lst) - len(keep)
        pool["pools"][cls][key][s] = keep
    if n:
        log.append(f"{cls}: removed {len(ids)} mod(s) ({why})")


def remove_family(cls, fam, why):
    ids = {m[1] for _, _, lst in entries(cls) for m in lst if m[0] == fam}
    remove_ids(cls, ids, f"{fam}: {why}")
    before = len(rows)
    rows[:] = [r for r in rows if not (r["Item class"] == cls and r["Mod family"] == fam)]
    return before - len(rows)


def rebuild_rows(cls, fam, side):
    """Point the family's T1/T2 rows at the top two tiers still in the pool."""
    lad = ladder(cls, side, fam)
    for r in rows:
        if r["Item class"] == cls and r["Mod family"] == fam:
            i = 0 if r["Tier"] == "T1" else 1
            if i >= len(lad):
                r["_drop"] = 1
                continue
            m = mods[lad[i]]
            r.update({"Affix": side.title(), "Mod": text_of.get(lad[i]) or clean(m["text"]),
                      "Affix name": m.get("name", ""), "Item level": m["required_level"],
                      "Tiers in family": len(lad), "Mod ID": lad[i]})
    rows[:] = [r for r in rows if not r.pop("_drop", 0)]


# ---- 1. mods that can no longer roll ----
remove_family("Gloves", "CriticalStrikeMultiplier", "Critical Damage Bonus can no longer roll on Gloves")
for name in ("Cremating", "Entombing", "Electrocuting"):
    ids = {m[1] for _, _, lst in entries("Quivers", "prefix") for m in lst if mods[m[1]].get("name") == name}
    fam = next(m[0] for _, _, lst in entries("Quivers", "prefix") for m in lst if m[1] in ids)
    remove_ids("Quivers", ids, f"{name} no longer rolls on Quivers")
    rebuild_rows("Quivers", fam, "prefix")
for fam in ("CriticalStrikeChance", "AttackCriticalStrikeChance", "SpellCriticalStrikeChance",   # crit chance
            "AttackCriticalStrikeMultiplier", "SpellCritMultiplierForJewel", "SpearCriticalDamage",  # typed crit dmg
            "BaseChanceToBleed", "AttacksBlindOnHitChance", "DazeBuildup", "IncisionChance",
            "BowAttackSpeedForJewel", "CrossbowSpeed", "SpearAttackSpeed", "StaffAttackSpeedForJewel"):
    remove_family("Jewels", fam, "no longer rolls on Jewels")

# desecrated outcomes (data/PoE2_mod_extra.json)
gone = {"AbyssModGlovesAmanamuSuffixDazeChance": "of Amanamu Gloves Daze",
        "AbyssModGlovesUlamanSuffixIncisionChance": "Desecrated Incision chance",
        "AbyssModGlovesUlamanSuffixBleedChance": "Desecrated Bleeding chance",
        "AbyssModJewelPrefixBleedChanceAndMagnitude": "Desecrated Bleeding chance"}
for cls, keys in extra["desecrated_pools"].items():
    for key, p in keys.items():
        for side, lst in p.items():
            keep = [m for m in lst if m[1] not in gone]
            if len(keep) != len(lst):
                log.append(f"{cls} desecrated: removed " + ", ".join(sorted({gone[m[1]] for m in lst if m[1] in gone})))
            p[side] = keep
            for m in keep:
                if m[1] == "AbyssModWandUlamanPrefixBleedMagnitude":
                    m[0] = "DamageOverTime"
                    text_of[m[1]] = "(74-89)% increased Damage over Time"
                    log.append(f"{cls} desecrated: Bleeding Magnitude prefix replaced by (74-89)% increased Damage over Time")

# ---- 2. caster gem levels: suffix -> prefix, lower caps ----
CAPS = {"Staves": (4, 5), "Wands": (3, 4), "Foci": (1, 1)}       # (all Spell Skills, one spell type)
for cls, (cap_all, cap_one) in CAPS.items():
    fams = {m[0] for _, _, lst in entries(cls, "suffix") for m in lst if "SpellSkillGemLevel" in m[0]
            and "Minion" not in m[0]}
    for fam in sorted(fams):
        cap = cap_all if fam.startswith("GlobalIncreaseSpellSkillGemLevel") else cap_one
        drop = set()
        for mid in ladder(cls, "suffix", fam):
            nums = [int(x) for x in re.findall(r"\d+", clean(mods[mid]["text"]).split(" to Level")[0])]
            lo, hi = min(nums), max(nums)
            if lo > cap:
                drop.add(mid)
            elif hi > cap:
                text_of[mid] = re.sub(r"\+\(?\d+(-\d+)?\)?", f"+{cap}" if lo == cap else f"+({lo}-{cap})",
                                      clean(mods[mid]["text"]), count=1)
        for key, s, lst in list(entries(cls, "suffix")):
            move = [m for m in lst if m[0] == fam and m[1] not in drop]
            pool["pools"][cls][key]["suffix"] = [m for m in lst if m[0] != fam]
            pool["pools"][cls][key]["prefix"] += move
        rebuild_rows(cls, fam, "prefix")
        log.append(f"{cls}: {fam} is now a prefix, up to +{cap}" + (f" ({len(drop)} top tier(s) gone)" if drop else ""))

# ---- 3. new Tier 1 ranges (T2 scaled from the old T2/T1 ratio: an estimate) ----
def retier(cls, fam, lo1, hi1, template=None):
    t = {r["Tier"]: r for r in rows if r["Item class"] == cls and r["Mod family"] == fam}
    if "T1" not in t:
        return
    num = r"\(?(-?[\d.]+)(?:-(-?[\d.]+))?\)?"
    o1 = re.search(num, t["T1"]["Mod"])
    olo1, ohi1 = float(o1.group(1)), float(o1.group(2) or o1.group(1))
    def put(r, lo, hi):
        rng = f"({lo}-{hi})" if lo != hi else f"{lo}"
        txt = template.replace("#", rng) if template else re.sub(num, rng, r["Mod"], count=1)
        r["Mod"] = txt
        text_of[r["Mod ID"]] = txt
    put(t["T1"], lo1, hi1)
    if "T2" in t:
        o2 = re.search(num, t["T2"]["Mod"])
        olo2, ohi2 = float(o2.group(1)), float(o2.group(2) or o2.group(1))
        lo2 = round(lo1 * olo2 / olo1)
        hi2 = min(round(hi1 * ohi2 / ohi1), lo1 - 1)
        put(t["T2"], min(lo2, hi2), hi2)
    log.append(f"{cls}: {fam} T1 now {lo1}-{hi1}" + (" (T2 estimated)" if "T2" in t else ""))


WEAPONS = sorted({r["Item class"] for r in rows if r["Mod family"] == "LocalBaseCriticalStrikeChance"})
for cls in WEAPONS:
    retier(cls, "LocalBaseCriticalStrikeChance", 57, 66, "#% increased Critical Hit Chance")
retier("Sceptres", "AlliesInPresenceCriticalStrikeChance", 35, 40)
retier("Body Armours", "IncreasedLife", 225, 250)
retier("Amulets", "SpellDamage", 39, 45)
for fam in sorted({r["Mod family"] for r in rows if r["Item class"] == "Rings" and r["Tier"] == "T1"
                   and re.match(r"^\(\d+-\d+\)% increased (Fire|Cold|Lightning|Chaos) Damage$", r["Mod"])}):
    retier("Rings", fam, 35, 40)
for cls, lo, hi in (("Amulets", 21, 24), ("Rings", 21, 24), ("Wands", 28, 30), ("Foci", 28, 30), ("Staves", 43, 48)):
    retier(cls, "IncreasedCastSpeed", lo, hi)
retier("Quivers", "ProjectileSpeed", 36, 40)
retier("Quivers", "DamageWithBowSkills", 41, 45)

# ---- 4. renamed base ----
for b in pool["bases"].get("Spears", []):
    if b[0] == "Sword Spear":
        b[0] = "Bladed Spear"
        log.append("Spears: Sword Spear renamed Bladed Spear")

# ---- write ----
for mid, txt in text_of.items():
    if mid in extra["names"]:
        extra["names"][mid][1] = txt
pool["patch"] = STAMP
json.dump(pool, open(os.path.join(DATA, "PoE2_mod_pool.json"), "w", encoding="utf-8"), separators=(",", ":"))
json.dump(extra, open(os.path.join(DATA, "PoE2_mod_extra.json"), "w", encoding="utf-8"), separators=(",", ":"))
w = csv.DictWriter(open(csv_path, "w", newline="", encoding="utf-8"), fieldnames=fields)
w.writeheader()
w.writerows(rows)
print("\n".join(dict.fromkeys(log)))
