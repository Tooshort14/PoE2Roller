# Roll weight calibration (data/PoE2_tier_calibration.json): flattening keeps each stat's total chance,
# measured stats use their own setting, everything else uses Craft of Exile's weights as they are.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import poe2_affixes as AX
ok = 0


def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1


# --- tier calibration: flattening keeps each stat's total chance, measured stats use their own setting
raw = AX.ModPool(tier_alpha=1.0); cal = AX.ModPool()
check(isinstance(cal.tier_alpha, dict) and cal.tier_alpha["default"] == 1.0, "calibration file loaded by default (Craft of Exile as-is unless measured flatter)")
for cls_, base_, fam_ in (("Wands", "Twisted Wand", "WandMoreSpellDamage"), ("Bows", "Fanatic Bow", "LocalPhysicalDamagePercent"),
                          ("Rings", "Gold Ring", "IncreasedLife")):
    r_ = [m for m in raw.data[cls_][base_]["prefix"] if m[0] == fam_]
    c_ = [m for m in cal.data[cls_][base_]["prefix"] if m[0] == fam_]
    check(abs(sum(m[3] for m in r_) - sum(m[3] for m in c_)) < 1e-6, f"{fam_}: total weight kept")
    top_r, top_c = max(r_, key=lambda m: m[2]), max(c_, key=lambda m: m[2])
    check(top_c[3] >= top_r[3] - 1e-9, f"{fam_}: top tier never rarer than before")
def _fw(pool, fam):
    side = pool.data["Wands"]["Twisted Wand"]
    return sorted(m[3] for k in ("prefix", "suffix") for m in side[k] if m[0] == fam)
w_raw, w_cal = _fw(raw, "GlobalIncreaseColdSpellSkillGemLevelWeapon"), _fw(cal, "GlobalIncreaseColdSpellSkillGemLevelWeapon")
check(len(w_raw) > 1 and abs(w_cal[0] / w_cal[-1] - (w_raw[0] / w_raw[-1]) ** 0.35) < 1e-6, "wand cold levels: measured setting 0.35")
check(_fw(raw, "WandMoreSpellDamage") == _fw(cal, "WandMoreSpellDamage"), "wand spell damage: measured steep, kept as Craft of Exile")
check(AX.flatten_tiers([["F", "a", 1, 100, []], ["F", "b", 2, 400, []]], 0.0)[0][3] == 250, "0 = tiers equally likely")

print(f"calibration ok ({ok} checks)")
