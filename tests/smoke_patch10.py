# 1.0 patch checks (no tkinter needed). Run: python tests/smoke_patch10.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import poe2_affixes as AX

d = AX.AffixData()
assert not d.error, d.error
ok = []


def check(cond, what):
    assert cond, what
    ok.append(what)


def item(cls, blocks, rarity="Rare"):
    return f"Item Class: {cls}\nRarity: {rarity}\nTest Name\nTest Base\n--------\nItem Level: 82\n--------\n" + blocks


# shields split into three item classes in 1.0
life = d.family("Shields", "Prefix", "IncreasedLife")
t = AX.Target(life, ("T1",))
top = life.tiers["T1"][0]
for cls in ("Tower Shields", "Crest Shields", "Targes"):
    info, hits = AX.check_item([t], item(cls, f'{{ Prefix Modifier "{top["Affix name"]}" (Tier: 1) — Life }}\n'
                                              f'{top["Mod"]}\n'), d)
    check(info["item_class"] == "Shields" and info["item_class_raw"] == cls and hits, f"{cls} reads as Shields")

# caster gem levels are prefixes now; a renamed tier counts by the game's tier number and its lines
fam = d.family("Staves", "Prefix", "GlobalIncreaseSpellSkillGemLevelWeapon")
check(fam is not None and d.family("Staves", "Suffix", "GlobalIncreaseSpellSkillGemLevelWeapon") is fam,
      "staff +spell levels found as prefix, old saved suffix still loads")
t1, t12 = AX.Target(fam, ("T1",)), AX.Target(fam, ("T1", "T2"))
blk = lambda tier, line: f'{{ Prefix Modifier "Newname" (Tier: {tier}) — Caster, Gem }}\n{line}\n'
check(AX.check_item([t1], item("Staves", blk(1, "+4 to Level of all Spell Skills")), d)[1], "renamed T1 counts")
check(not AX.check_item([t1], item("Staves", blk(2, "+3 to Level of all Spell Skills")), d)[1], "renamed T2 no T1 hit")
check(AX.check_item([t12], item("Staves", blk(2, "+3 to Level of all Spell Skills")), d)[1], "renamed T2 counts")
check(not AX.check_item([t12], item("Staves", blk(3, "+2 to Level of all Spell Skills")), d)[1], "renamed T3 no hit")
old = '{ Suffix Modifier "of the Sorcerer" (Tier: 1) — Caster, Gem }\n+4 to Level of all Spell Skills\n'
check(not AX.check_item([t1], item("Staves", old), d)[1], "suffix block is not the prefix stat")

# a renamed hybrid block must not count as the single stat that shares one of its lines
bl = d.family("Body Armours", "Prefix", "IncreasedLife")
hyb = ('{ Prefix Modifier "Newhybrid" (Tier: 1) — Life, Armour }\n42(39-42)% increased Armour\n'
       '+33(30-33) to maximum Life\n')
check(not AX.check_item([AX.Target(bl, ("T1", "T2"))], item("Body Armours", hyb), d)[1], "renamed hybrid not life")
# a low tier (its name is not in the T1/T2 data) is judged by the tier number the game gives it
low = '{ Prefix Modifier "Hale" (Tier: 13) — Life }\n+15(10-19) to maximum Life\n'
check(not AX.check_item([AX.Target(bl, ("T1", "T2"))], item("Body Armours", low), d)[1], "low tier stays a miss")
known = '{ Prefix Modifier "Prime" (Tier: 1) — Life }\n+230(225-250) to maximum Life\n'
check(AX.check_item([AX.Target(bl, ("T1",))], item("Body Armours", known), d)[1], "known T1 name still a hit")

# removed and changed mods
check(d.family("Gloves", "Suffix", "CriticalStrikeMultiplier") is None, "no Critical Damage Bonus on gloves")
check(d.family("Quivers", "Prefix", "FireDamage").tiers["T1"][0]["Affix name"] == "Blasting", "quiver fire T1 Blasting")
check(d.family("Jewels", "Suffix", "CriticalStrikeChance") is None, "no crit chance on jewels")
check("increased Critical Hit Chance" in d.family("Bows", "Suffix", "LocalBaseCriticalStrikeChance").text(),
      "weapon crit is increased local crit")
pool = AX.ModPool()
check("Bladed Spear" in pool.data.get("Spears", {}) and "Sword Spear" not in pool.data.get("Spears", {}),
      "Sword Spear renamed Bladed Spear")
staff = next(iter(pool.data["Staves"].values()))
check(any(m[0] == "GlobalIncreaseSpellSkillGemLevelWeapon" for m in staff["prefix"])
      and not any(m[0] == "GlobalIncreaseSpellSkillGemLevelWeapon" for m in staff["suffix"]), "staff pool moved")

# prices follow the new league unless the user picked one
check(AX.pick_league("Runes of Aldur", ["Conquerors of Wraeclast", "Runes of Aldur"]) == "Conquerors of Wraeclast",
      "new league followed")
check(AX.pick_league("Runes of Aldur", ["Conquerors of Wraeclast", "Runes of Aldur"], True) == "Runes of Aldur",
      "picked league kept")
print(f"{len(ok)} checks passed")

# 11 December: caster "more" prefixes, new suffixes, Stout Crossbow
check(d.family("Staves", "Prefix", "WeaponSpellDamage").tiers["T1"][0]["Mod"] == "(88-99)% more Spell Damage",
      "staff Runic is more Spell Damage")
tor = d.family("Wands", "Suffix", "CasterCurseMagnitude")
blk2 = '{ Suffix Modifier "of Torment" (Tier: 1) — Caster, Curse }\n22(19-25)% increased Curse Magnitudes\n'
check(tor is not None and AX.check_item([AX.Target(tor, ("T1",))], item("Wands", blk2), d)[1], "of Torment hit")
check("Stout Crossbow" not in AX.ModPool().data.get("Crossbows", {}), "Stout Crossbow gone")
print(f"{len(ok)} checks passed (with Dec 11)")
