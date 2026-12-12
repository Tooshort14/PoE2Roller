# 1.0 checks against the rebuilt data (no tkinter needed). Run: python tests/smoke_patch10.py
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


def hit(target, cls, block):
    return bool(AX.check_item([target], item(cls, block), d)[1])


# shields are three item classes now; old saved "Shields" stats still load
for cls in ("Tower Shields", "Crest Shields", "Targes"):
    check(cls in d.classes, f"{cls} in the data")
life = d.family("Tower Shields", "Prefix", "IncreasedLife")
check(life is not None and d.family("Shields", "Prefix", "IncreasedLife") is life, "saved Shields stat loads")
top = life.tiers["T1"][0]
check(hit(AX.Target(life, ("T1",)), "Tower Shields",
          f'{{ Prefix Modifier "{top["Affix name"]}" (Tier: 1) — Life }}\n{top["Mod"]}\n'), "Tower Shield life hit")

# caster weapons: gem levels are prefixes, spell damage is "more", element prefixes are "gain as extra"
lv = d.family("Staves", "Prefix", "GlobalIncreaseSpellSkillGemLevelWeapon")
check(lv is not None and lv.tiers["T1"][0]["Mod"] == "+4 to Level of all Spell Skills", "staff +4 spell levels prefix")
check(d.family("Staves", "Suffix", "GlobalIncreaseSpellSkillGemLevelWeapon") is lv, "old saved suffix stat loads")
sd = d.family("Staves", "Prefix", "WeaponSpellDamage")
check(sd is not None and sd.tiers["T1"][0]["Mod"] == "(88-99)% more Spell Damage", "old staff spell damage -> more")
check(d.family("Wands", "Prefix", "FireDamageWeaponPrefix").family == "DamageGainedAsFire", "old wand fire -> gain as")
check(d.family("Bows", "Suffix", "LocalBaseCriticalStrikeChance").tiers["T1"][0]["Mod"]
      == "(57-66)% increased Critical Hit Chance", "old weapon crit -> increased local crit")
names = {r["Affix name"] for f in d.classes["Wands"].values() for r in f.tiers.get("T1", []) + f.tiers.get("T2", [])}
check({"of Torment", "of Hording", "of Collection", "of Putrefaction", "of Power"} <= names, "new wand suffixes")

# a tier name the data doesn't know counts by the game's tier number and the stat's exact lines
blk = lambda tier, line: f'{{ Prefix Modifier "Newname" (Tier: {tier}) — Caster, Gem }}\n{line}\n'
check(hit(AX.Target(lv, ("T1",)), "Staves", blk(1, "+4 to Level of all Spell Skills")), "unknown name, Tier 1 hit")
check(not hit(AX.Target(lv, ("T1",)), "Staves", blk(2, "+3 to Level of all Spell Skills")), "Tier 2 is no T1 hit")
check(not hit(AX.Target(lv, ("T1", "T2")), "Staves", blk(3, "+2 to Level of all Spell Skills")), "Tier 3 no hit")
bl = d.family("Body Armours", "Prefix", "IncreasedLife")
hyb = ('{ Prefix Modifier "Newhybrid" (Tier: 1) — Life, Armour }\n42(39-42)% increased Armour\n'
       '+45(42-49) to maximum Life\n')
check(not hit(AX.Target(bl, ("T1", "T2")), "Body Armours", hyb), "unknown hybrid is not the life stat")
check(bl.tiers["T1"][0]["Mod"] == "+(225-250) to maximum Life", "body armour life T1 225-250")

# removed / changed mods
t1 = lambda cls: [r["Mod"] for f in d.classes[cls].values() for r in f.tiers.get("T1", [])]
check(not any("Critical Damage Bonus" in m for m in t1("Gloves")), "no Critical Damage Bonus on gloves")
check(any("increased Critical Hit Chance" in m for m in t1("Gloves")), "crit chance on gloves")
check(not any(m.endswith("to Critical Hit Chance") for m in t1("Bows")), "weapon crit is increased local crit")
pool = AX.ModPool()
check("Bladed Spear" in pool.data.get("Spears", {}), "Bladed Spear")
check(pool.data.get("Traps"), "Traps have bases")

# prices follow the new league unless the user picked one
check(AX.pick_league("Runes of Aldur", ["Conquerors of Wraeclast", "Runes of Aldur"]) == "Conquerors of Wraeclast",
      "new league followed")
check(AX.pick_league("Runes of Aldur", ["Conquerors of Wraeclast", "Runes of Aldur"], True) == "Runes of Aldur",
      "picked league kept")
print(f"{len(ok)} checks passed")
