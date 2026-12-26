# Build crafter, piece A (2026-12-20): a Path of Building 2 build's stages (item sets) and items, each rare's mods
# matched to the game's mod pool, and a click filling the Craft planner. No network, stubbed tkinter.
# Run: python tests/smoke_pobcraft.py
import os, sys, json, inspect, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import poe2_pobcraft as PC
import poe2_affixes as AX
from poe2_build import encode

ok = 0


def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1


pool = AX.ModPool()
extra = AX.ModExtra()
HELM = """Rarity: RARE
Sun Helmet
Gladiatorial Helm
Unique ID: 1a2b
Item Level: 84
Quality: 20
Sockets: S S
Rune: Desert Rune
LevelReq: 80
Implicits: 0
{tags:life}+152 to maximum Life
+95 to Armour
+88 to Evasion Rating
85% increased Armour and Evasion
{tags:fire}+43% to Fire Resistance
+38% to Cold Resistance
+48% to Lightning Resistance
{rune}+12% to Fire Resistance"""
HYBRID = """Rarity: RARE
Plain Cap
Gladiatorial Helm
Item Level: 82
Implicits: 0
35% increased Armour and Evasion
+38 to maximum Life
+20% to Cold Resistance"""
CRAFTED = """Rarity: RARE
New Item
Kamasan Tiara
Crafted: true
Prefix: {range:0.5}LocalIncreasedEnergyShield8
Prefix: {range:0}LocalIncreasedEnergyShieldPercent6
Prefix: None
Suffix: {range:1}ColdResist7
Suffix: None
Suffix: None
Item Level: 82
LevelReq: 75
Implicits: 0
{range:0.5}+(61-73) to maximum Energy Shield
{range:0}(80-91)% increased Energy Shield
{range:1}+(36-40)% to Cold Resistance"""
BELT = """Rarity: UNIQUE
Headhunter
Leather Belt
Implicits: 1
+(20-30) to maximum Life
+(40-55) to Strength
Corrupted"""
AMULET = """Rarity: RARE
Sun Amulet
Scarlet Pendant
Item Level: 74
Implicits: 1
{corrupted}+1 to Level of all Minion Skills
+80 to maximum Life
+30% to Fire Resistance"""
JEWEL = """Rarity: RARE
Sun Spark
Sapphire
Implicits: 0
10% increased Spell Damage"""
XML = f"""<PathOfBuilding2><Build level="94" className="Warrior" ascendClassName="Warbringer"/>
<Tree activeSpec="1"><Spec title="Early maps"><Sockets><Socket nodeId="1" itemId="7"/></Sockets></Spec></Tree>
<Items activeItemSet="2">
<Item id="1">{HELM}</Item><Item id="2">{BELT}</Item><Item id="3">{CRAFTED}</Item><Item id="4">{AMULET}</Item>
<Item id="5">{HYBRID}</Item><Item id="7">{JEWEL}</Item>
<ItemSet id="1" title="Campaign"><Slot name="Helmet" itemId="5"/><Slot name="Belt" itemId="0"/></ItemSet>
<ItemSet id="2" title="Early maps"><Slot name="Belt" itemId="2"/><Slot name="Helmet" itemId="1"/>
<Slot name="Amulet" itemId="4"/><Slot name="Flask 1" itemId="3"/></ItemSet>
<ItemSet id="3" title="Late maps"><Slot name="Helmet" itemId="3"/></ItemSet>
</Items></PathOfBuilding2>"""

# ---- links: pobb.in is read (on a click), poe.ninja refused, a code is not a link
check(PC.build_link("https://pobb.in/sQ7kR2xV") == ("https://pobb.in/sQ7kR2xV/raw", None), "pobb.in link")
check(PC.build_link("pobb.in/u/someone/sQ7kR2xV/raw")[0] == "https://pobb.in/sQ7kR2xV/raw", "pobb.in raw link")
check(PC.build_link("https://poe.ninja/poe2/builds/x")[0] is None and "poe.ninja" in PC.build_link("poe.ninja/x/y")[1],
      "poe.ninja refused")
check(PC.build_link(encode(XML)) == (None, None), "a code isn't a link")
seen = {}


class R:
    def __init__(self, url): self.url = url
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def read(self): return encode(XML).encode()


got = PC.fetch_code("https://pobb.in/x/raw", "0.17.0", opener=lambda req, timeout=15: (seen.update(ua=req.get_header("User-agent"), url=req.full_url), R(req.full_url))[1])
check(got == encode(XML) and seen["ua"].startswith("RollsOfExile/0.17.0") and seen["url"].endswith("/raw"), seen)

# ---- the build: stages in PoB's order with their titles, slots in reading order, flasks left out, jewels by tree
b = PC.PobBuild(encode(XML))
check(b.cls == "Warbringer" and b.level == 94, (b.cls, b.level))
check([s.title for s in b.stages] == ["Campaign", "Early maps", "Late maps"], [s.title for s in b.stages])
check(b.stages[b.active].title == "Early maps", "the build's active set opens first")
em = b.stage("Early maps")
check([i.slot for i in em.items] == ["Helmet", "Amulet", "Belt", "Jewel"], [i.slot for i in em.items])
check(b.stage("Nope").title == "Early maps", "unknown stage = the active one")
helm = em.items[0]
check(helm.rarity == "rare" and helm.name == "Sun Helmet" and helm.base == "Gladiatorial Helm" and helm.ilvl == 84,
      (helm.rarity, helm.name, helm.base, helm.ilvl))
check(len(helm.mods) == 8 and ("+12% to Fire Resistance", {"rune"}) in helm.mods, helm.mods)
belt = em.items[2]
check(belt.rarity == "unique" and belt.corrupted and len(belt.implicits) == 1, "unique belt read")
amu = em.items[1]
check(amu.implicits and "corrupted" in amu.implicits[0][1] and len(amu.mods) == 2, amu.implicits)
crafted = b.stage("Late maps").items[0]
check(crafted.mod_ids == [("prefix", "LocalIncreasedEnergyShield8"), ("prefix", "LocalIncreasedEnergyShieldPercent6"),
                          ("suffix", "ColdResist7")], crafted.mod_ids)
check(crafted.mods[0][0] == "+67 to maximum Energy Shield" and crafted.mods[1][0] == "80% increased Energy Shield"
      and crafted.mods[2][0] == "+40% to Cold Resistance", "PoB's {range} rolls turned into numbers")

# ---- mods -> stat family and tier on that base
po = pool.data["Helmets"]["Gladiatorial Helm"]
ms, left = PC.match_item(helm, po, extra.names)
got = {(m.side, m.family): (m.tier, m.above) for m in ms}
check(got == {("prefix", "IncreasedLife"): (2, False), ("prefix", "LocalBaseArmourAndEvasionRating"): (1, False),
              ("prefix", "LocalArmourAndEvasion"): (2, False), ("suffix", "FireResistance"): (1, False),
              ("suffix", "ColdResistance"): (2, False), ("suffix", "LightningResistance"): (1, True)}, got)
check(not left and [m.side for m in ms] == ["prefix"] * 3 + ["suffix"] * 3, (left, [m.family for m in ms]))
# the hybrid that CAN explain both lines is one stat, not two
ms2, left2 = PC.match_item(b.stages[0].items[0], po, extra.names)
check({m.family for m in ms2} == {"LocalIncreasedArmourAndEvasionAndLife", "ColdResistance"} and not left2,
      [m.family for m in ms2])
# a PoB-crafted item: its saved mod ids decide
mc, lc = PC.match_item(crafted, pool.data["Helmets"]["Kamasan Tiara"], extra.names)
check({(m.family, m.tier) for m in mc} == {("LocalEnergyShield", 1), ("LocalEnergyShieldPercent", 2),
                                         ("ColdResistance", 2)} and not lc, [(m.family, m.tier) for m in mc])

# ---- a line with two numbers: "Adds 1 to 94" has the 1 of the best tier, but it's the 94 that counts (every line went by its first number until 0.23.0)
from types import SimpleNamespace as Thing
import random as _random, re
alone = lambda cls, base, *lines: PC.match_item(Thing(mods=[(x, set()) for x in lines], mod_ids=[]), pool.data[cls][base], extra.names, slots=pool.slots(cls, base))
bow = next(iter(pool.data["Bows"])); got, _l = alone("Bows", bow, "Adds 1 to 94 Lightning Damage")
check(len(got) == 1 and got[0].fam.ranges("adds # to # lightning damage", got[0].tier)[1][0] <= 94 <= got[0].fam.ranges("adds # to # lightning damage", got[0].tier)[1][1] and got[0].tier > 1, (got[0].tier, got[0].fam.tiers))
RANGE_ = re.compile(r"\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\)"); dice = _random.Random(5)
def rolled(text): return RANGE_.sub(lambda k: f"{round(dice.uniform(float(k[1]), float(k[2])), 2):g}" if "." in k[0] else str(dice.randint(*sorted((int(k[1]), int(k[2]))))), text)
fits = lambda m_, line: all(lo - 1e-6 <= float(x) <= hi + 1e-6 for x, (lo, hi) in zip(re.findall(r"\d+(?:\.\d+)?", line), m_.fam.ranges(PC.template(line), m_.tier)))
tried_, right = 0, 0
for cls, bases in pool.data.items():
    if cls in ("Waystones", "Tablet"): continue
    base = next(iter(bases))
    for f in PC.families(bases[base], extra.names):
        for i in range(len(f.tiers)):
            lines = rolled(extra.names[f.tiers[i][0]][1]).split(" / "); got, _l = alone(cls, base, *lines); mine = [x for x in got if (x.side, x.family) == (f.side, f.family)]
            check(not mine or len(got) > 1 or all(fits(mine[0], x) for x in lines), ("a tier that can roll these numbers", cls, lines, mine and mine[0].tier, i + 1))
            tried_ += 1; right += bool(mine) and mine[0].tier == i + 1
check(tried_ > 3000 and right >= .985 * tried_, ("the tier it was made from; the ranges of two tiers can overlap", right, tried_))
# two stats that add up in one line are worked out together: the tiers shown can roll the sum
helm_ = next(b_ for b_ in pool.data["Body Armours"] if {("prefix", "IncreasedLife"), ("prefix", "LocalIncreasedArmourAndLife"), ("prefix", "LocalPhysicalDamageReductionRatingPercent")} <= {(f.side, f.family) for f in PC.families(pool.data["Body Armours"][b_], extra.names)})
fam_ = {f.family: f for f in PC.families(pool.data["Body Armours"][helm_], extra.names)}; n_ok = 0
for _ in range(60):
    pick = {k: dice.randrange(len(fam_[k].tiers)) for k in ("IncreasedLife", "LocalIncreasedArmourAndLife", "LocalPhysicalDamageReductionRatingPercent")}
    a_, (b_, l_), p_ = (rolled(extra.names[fam_["IncreasedLife"].tiers[pick["IncreasedLife"]][0]][1]), rolled(extra.names[fam_["LocalIncreasedArmourAndLife"].tiers[pick["LocalIncreasedArmourAndLife"]][0]][1]).split(" / "),
                        rolled(extra.names[fam_["LocalPhysicalDamageReductionRatingPercent"].tiers[pick["LocalPhysicalDamageReductionRatingPercent"]][0]][1]))
    num_ = lambda x: int(re.search(r"\d+", x)[0]); got, left_ = alone("Body Armours", helm_, f"+{num_(a_) + num_(l_)} to maximum Life", f"{num_(p_) + num_(b_)}% increased Armour")
    for t_, x in (("+# to maximum life", num_(a_) + num_(l_)), ("#% increased armour", num_(p_) + num_(b_))):
        on_ = [g.fam.ranges(t_, g.tier)[0] for g in got if t_ in g.fam.temps]; n_ok += sum(r_[0] for r_ in on_) - 1e-6 <= x <= sum(r_[1] for r_ in on_) + 1e-6
    check(not left_, (left_, a_, b_, l_, p_))
check(n_ok >= 114, ("the sums fit the tiers that are shown", n_ok, 120))

# ---- the likeliest mods and tiers that give exactly these numbers, and what the numbers leave open is said (the number check of 25 Dec 2026: one made-up rare in five
# showed a wrong tier as if it was sure, 7% of them one that can't roll the number at all)
got, left_ = alone("Body Armours", "Hermit Garb", "25% increased Evasion and Energy Shield", "+46 to maximum Life", "+74 to Evasion Rating", "+23 to maximum Energy Shield", "+12 to Intelligence")
check(not left_ and {(m_.family, m_.tier) for m_ in got} == {("LocalIncreasedEvasionAndEnergyShieldAndLife", 4), ("IncreasedLife", 12), ("LocalBaseEvasionRatingAndEnergyShield", 5), ("Intelligence", 7)}, [(m_.family, m_.tier) for m_ in got])
note_ = PC.open_tiers(got); check("+46 to maximum Life" in note_ and 'a part of "+46 to maximum Life": T12 (T10 fits too)' in note_ and '"25% increased Evasion and Energy Shield" and a part of "+46 to maximum Life": T4' in note_ and "Intelligence" not in note_ and "Evasion Rating" not in note_, note_)
check(note_ in PC.warnings(Thing(corrupted=False, sanctified=False), got, []) and PC.open_tiers(alone("Rings", "Gold Ring", "+80 to maximum Life")[0]) == "", "said on the item; nothing to say when it's clear")
two_ = [PC.Match(got[0].fam, 3, ["+9 to Dexterity"], other=[0]), PC.Match(got[0].fam, 3, ["+8 to Dexterity"], other=[2, 4, 5])]; check('"+9 to Dexterity": T3 (it can also come from other stats)' in PC.open_tiers(two_) and '"+8 to Dexterity": T3 (T2, T4 or T5 fit too)' in PC.open_tiers(two_), PC.open_tiers(two_))
def whole_rare(cls, base):
    """[(side, family, mod id)] of a made-up rare with every slot full, as the game rolls them."""
    one, cap, got_, groups = pool.data[cls][base], dict(zip(("prefix", "suffix"), pool.slots(cls, base))), [], set()
    for side in cap:
        for _ in range(cap[side]):
            can = [r_ for r_ in one.get(side, []) if r_[3] > 0 and not groups & set(r_[4]) and r_[0] not in {g[1] for g in got_}]
            if can:
                r_ = dice.choices(can, [x[3] for x in can])[0]; got_.append((side, r_[0], r_[1])); groups |= set(r_[4])
    return got_
def summed(texts):
    """Two mods on one line: the game shows the sum."""
    by = {}
    for t_ in texts: by.setdefault(re.sub(r"\d+(?:\.\d+)?", "#", t_), []).append([float(x) for x in re.findall(r"\d+(?:\.\d+)?", t_)])
    return [re.sub("#", lambda _m, it=iter([sum(v) for v in zip(*vs)]): f"{round(next(it), 2):g}", k) for k, vs in by.items()]
kinds_ = [(c_, next(iter(b_))) for c_, bs in pool.data.items() if c_ not in ("Waystones", "Tablet", "Relics", "Charms", "Life Flasks", "Mana Flasks") for b_ in [{id(p_): n_ for n_, p_ in bs.items()}.values()]]
n_, right, sure_, wrong_ = 0, 0, 0, []
for _ in range(400):
    cls, base = dice.choice(kinds_); real_ = whole_rare(cls, base); lines = summed([x for _s, _f, mid in real_ for x in rolled(extra.names[mid][1]).split(" / ")])
    got, left_ = alone(cls, base, *lines)
    if left_: continue                                                      # "+1 Cooldown Use" beside "+2 Cooldown Uses": a line that isn't known
    have_ = {(m_.side, m_.family, m_.fam.tiers[m_.tier - 1][0]) for m_ in got}; n_ += 1; right += have_ == set(real_)
    for x in lines:
        on_ = [m_.fam.ranges(PC.template(x), m_.tier) for m_ in got if PC.template(x) in m_.fam.temps]
        check(all(sum(r_[j][0] for r_ in on_) - .011 <= float(v_) <= sum(r_[j][1] for r_ in on_) + .011 for j, v_ in enumerate(re.findall(r"\d+(?:\.\d+)?", x))), ("the tiers shown give this number", cls, x, [(m_.family, m_.tier) for m_ in got]))
    for m_ in got: sure_ += not m_.other; wrong_ += [(cls, lines, m_.family, m_.tier)] * (not m_.other and (m_.side, m_.family, m_.fam.tiers[m_.tier - 1][0]) not in real_)
check(n_ > 380 and right > .8 * n_ and len(wrong_) <= .005 * sure_, ("a tier that is shown as sure is right", n_, right, sure_, wrong_[:3]))

# ---- item level: the lowest that can roll every floor tier; the planner's depth at that level
lvl, why = PC.auto_ilvl(ms, {})
check(lvl == 82 and why.family == "FireResistance", (lvl, why and why.family))
floors = {(m.side, m.family): m.tier for m in ms}
floors[("suffix", "FireResistance")] = 2
floors[("suffix", "LightningResistance")] = 2
lvl2, why2 = PC.auto_ilvl(ms, floors)
check(lvl2 == 71, lvl2)
lvl3, why3 = PC.auto_ilvl(ms, floors, pool.level("Helmets", "Gladiatorial Helm"))
check(lvl3 == 80 and why3 is None, "never below the base's drop level (Gladiatorial Helm: 80)")
life = next(m for m in ms if m.family == "IncreasedLife")
check(life.fam.depth_at(4, 82) == 4 and life.fam.depth_at(4, 54) == 2 and life.fam.depth_at(2, 40) == 0,
      (life.fam.depth_at(4, 82), life.fam.depth_at(4, 54), life.fam.depth_at(2, 40)))

# ---- real PoB2 exports (owner's builds, 2026-12-20): PoB keeps the numbers and puts its rolls in <ModRange>
RING = """Rarity: RARE
Bramble Nail
Gold Ring
Unique ID: 05be
Item Level: 79
LevelReq: 60
Implicits: 1
15% increased Rarity of Items found
{fractured}19% increased Rarity of Items found
Adds 25 to 43 Cold damage to Attacks
Adds 4 to 85 Lightning damage to Attacks
+39% to Cold Resistance
+37% to Lightning Resistance
{desecrated}16% increased Rarity of Items found"""
TIARA = """Rarity: RARE
Sorrow Shelter
Ancestral Tiara
Energy Shield: 510
Item Level: 80
Quality: 22
Sockets: S S
Rune: Legacy of Keeper of the Arc
LevelReq: 80
Implicits: 1
{enchant}{rune}Bonded: +10% to all Elemental Resistances
{fractured}+36% to Lightning Resistance
139% increased Energy Shield
+49 to maximum Life
16% increased Rarity of Items found
+39% to Fire Resistance
{desecrated}+66 to maximum Energy Shield"""
GLOVES = """Rarity: RARE
Corruption Caress
Stalking Bracers
Item Level: 79
Sockets: S S
Rune: Kolr's Hunt
Rune: Idol of Sirrius
Implicits: 1
{enchant}{rune}Can roll Marksman modifiers
{fractured}+32 to Dexterity
99% increased Evasion Rating
Adds 4 to 63 Lightning damage to Attacks
+2 to Level of all Projectile Skills
{desecrated}39% increased Projectile Speed
{crafted}18% increased Rarity of Items found
Twice Corrupted"""
ri = PC.PobItem("Ring 1", RING)
check(ri.implicits[0][0] == "15% increased Rarity of Items found" and len(ri.mods) == 6, "ring implicit apart")
mr, lr = PC.match_item(ri, pool.data["Rings"]["Gold Ring"], extra.names, extra.desecrated_pool("Rings", "Gold Ring"))
fams = {m.family: m.lines for m in mr}
check(fams.get("ItemFoundRarityIncreasePrefix") == ["19% increased Rarity of Items found"]
      and fams.get("ItemFoundRarityIncrease") == ["16% increased Rarity of Items found"] and not lr,
      "two lines with one pattern: a prefix and a suffix, one line each")
ti = PC.PobItem("Helmet", TIARA)
check(ti.runes == ["Legacy of Keeper of the Arc"] and len(ti.implicits) == 1, ti.runes)
mt, lt = PC.match_item(ti, pool.data["Helmets"]["Ancestral Tiara"], extra.names,
                       extra.desecrated_pool("Helmets", "Ancestral Tiara"))
es = next(m for m in mt if m.family == "LocalEnergyShieldPercent")
check(es.tier == 1 and not es.above, "139% = ES% + the hybrid's ES%: the hybrid's share comes off (not above max)")
check(any(m.family == "LocalIncreasedEnergyShieldAndLife" for m in mt) and not lt, [m.family for m in mt])
gi = PC.PobItem("Gloves", GLOVES)
check(gi.corrupted and gi.runes == ["Kolr's Hunt", "Idol of Sirrius"], "twice corrupted, runes read")
one = pool.with_rune("Gloves", "Stalking Bracers", "Kolr's Hunt")
mg, lg = PC.match_item(gi, one, {**pool.rune_names, **extra.names}, extra.desecrated_pool("Gloves", "Stalking Bracers"))
check(not lg and any("GlobalIncreaseProjectileSkillGemLevel" in m.family for m in mg),
      "a rune's extra mods (Marksman) count")

# PoB2 links an item set to a loadout by its title, with an "{id}" tag (PathOfBuilding-PoE2 #1865): not shown
tagged = PC.PobBuild(encode(XML.replace('title="Early maps"', 'title="Early maps {2}"')))
check([s.title for s in tagged.stages] == ["Campaign", "Early maps", "Late maps"], [s.title for s in tagged.stages])
# ---- more stages from more codes (a guide site exports one stage per code)
one = PC.PobBuild(encode(XML.replace('<ItemSet id="1" title="Campaign">', '<ItemSet id="1" title="Default">')))
two = PC.PobBuild(encode(XML))
got = one.add(PC.PobBuild(encode(XML)), "Campaign 1-21")
check(got == ["Campaign 1-21 · Campaign", "Campaign 1-21 · Early maps", "Campaign 1-21 · Late maps"], got)
solo = PC.PobBuild(encode(XML.replace('<ItemSet id="2" title="Early maps">', '<ItemSet id="9" title="x">')
                          .replace('<ItemSet id="1" title="Campaign"><Slot name="Helmet" itemId="5"/><Slot name="Belt" itemId="0"/></ItemSet>', '')
                          .replace('<ItemSet id="3" title="Late maps"><Slot name="Helmet" itemId="3"/></ItemSet>', '')))
check(len(solo.stages) == 1, [s.title for s in solo.stages])
check(two.add(solo, "Early maps") == ["Early maps (2)"], "a name already used gets a number")

# ---- the game's Build Planner files (.build: JSON) and Mobalytics' "Download Build File" (.zip, one .build per
# stage). Made-up content in the same shape as the real files.
import zipfile, io as _io
def planner(name, slots):
    return json.dumps({"author": "Tester", "link": "https://example.com/builds/sun-warbringer", "ascendancy": "Warrior1",
                       "name": name, "passives": [], "skills": [], "inventory_slots": slots})
S1 = planner("Campaign - [1.0] Sun Warbringer Guide", [
    {"inventory_id": "Weapon1", "slot_x": 0, "slot_y": 0, "unique_name": "Sunder Maul"},
    {"additional_text": "Gladiatorial Helm\n1. +152 to maximum Life\n2. +43% to Fire Resistance\n3. +38% to Cold Resistance",
     "inventory_id": "Helm1", "level_interval": [80, 100], "slot_x": 0, "slot_y": 0},
    {"additional_text": "Transcendent Life Flask\n1. 46% increased Amount Recovered", "inventory_id": "Flask1",
     "level_interval": [50, 100], "slot_x": 0, "slot_y": 0}])
S2 = planner("Early Maps - [1.0] Sun Warbringer Guide", [
    {"additional_text": "Runeforged Kamasan Tiara\n1. +160 to maximum Life\n2. +42 to maximum Energy Shield",
     "inventory_id": "Helm1", "level_interval": [75, 100], "slot_x": 0, "slot_y": 0},
    {"additional_text": "Gold Ring\n1. +39% to Cold Resistance", "inventory_id": "Ring2", "slot_x": 0, "slot_y": 0}])
pb = PC.PlannerBuild([("Campaign - [1.0] Sun Warbringer Guide.build", S1.encode()),
                      ("Early Maps - [1.0] Sun Warbringer Guide.build", S2.encode())], "[1.0] Sun Warbringer Guide")
check([st.title for st in pb.stages] == ["Campaign", "Early Maps"], [st.title for st in pb.stages])
check(pb.cls == "[1.0] Sun Warbringer Guide" and pb.level == 0, (pb.cls, pb.level))
c1 = pb.stages[0].items
check([i.slot for i in c1] == ["Weapon 1", "Helmet"], "flasks and charms left out, slots named like PoB's")
check(c1[0].rarity == "unique" and c1[0].name == "Sunder Maul", "uniques by name")
check(c1[1].rarity == "rare" and c1[1].base == "Gladiatorial Helm" and c1[1].levels == (80, 100)
      and [m for m, _f in c1[1].mods] == ["+152 to maximum Life", "+43% to Fire Resistance", "+38% to Cold Resistance"],
      "rares: base, numbered stat lines, the level range it's used in")
mp, lp = PC.match_item(c1[1], po, extra.names)
check({m.family for m in mp} == {"IncreasedLife", "FireResistance", "ColdResistance"} and not lp, [m.family for m in mp])
check(pb.stages[1].items[1].slot == "Ring 2" and pb.stages[1].items[0].base == "Runeforged Kamasan Tiara", "ring 2")
ws = PC.PlannerBuild([("x.build", planner("Swap - [1.0] Sun", [
    {"additional_text": "Chiming Staff\n1. +3 to Level of all Spell Skills", "inventory_id": "Weapon2", "slot_x": 0, "slot_y": 0},
    {"additional_text": "Antler Focus\n1. +20 to maximum Energy Shield", "inventory_id": "Offhand1", "slot_x": 0, "slot_y": 0},
    {"additional_text": "Withered Wand\n1. 30% more Spell Damage", "inventory_id": "Weapon1", "slot_x": 0, "slot_y": 0}]).encode())])
check([(i.slot, i.label) for i in ws.stages[0].items] == [("Weapon 1", "Weapon"), ("Weapon 2", "Off hand"),
                                                          ("Weapon 1 Swap", "Weapon swap")], "weapon sets: main, off hand, swap")
# a guide value under the lowest tier (older patch, typed by hand): that stat's lowest tier, not "not plannable"
low = PC.PobItem("Helmet", "Rarity: RARE\nX\nBeaded Circlet\nImplicits: 0\n+8 to maximum Energy Shield\n+12% to Fire Resistance")
ml, ll = PC.match_item(low, pool.data["Helmets"]["Beaded Circlet"], extra.names)
check(not ll and {m.family: m.tier for m in ml}.get("LocalEnergyShield") == len(next(m for m in ml if m.family == "LocalEnergyShield").fam.tiers),
      [(m.family, m.tier) for m in ml])
buf = _io.BytesIO()
with zipfile.ZipFile(buf, "w") as z:
    z.writestr("Campaign - [1.0] Sun Warbringer Guide.build", S1)
    z.writestr("Early Maps - [1.0] Sun Warbringer Guide.build", S2)
d2 = tempfile.mkdtemp()
zp = os.path.join(d2, "[1.0] Sun Warbringer Guide.zip")
open(zp, "wb").write(buf.getvalue())
zb = PC.load_build_file(zp)
check([st.title for st in zb.stages] == ["Campaign", "Early Maps"] and zb.cls == "[1.0] Sun Warbringer Guide",
      "Mobalytics' zip: every stage, titled, guide name from the file name")
bp = tempfile.mkdtemp()
for n, data in (("Campaign - [1.0] Sun Warbringer Guide.build", S1), ("Early Maps - [1.0] Sun Warbringer Guide.build", S2),
                ("Other - someone else.build", planner("Other - x", []).replace("sun-warbringer", "other"))):
    open(os.path.join(bp, n), "w", encoding="utf-8").write(data)
fb = PC.load_build_file(os.path.join(bp, "Early Maps - [1.0] Sun Warbringer Guide.build"))
check([st.title for st in fb.stages] == ["Campaign", "Early Maps"], "a .build in the game's folder: its guide's stages")
try:
    PC.load_build_file(os.path.join(bp, "nope.zip")); check(False, "missing file")
except (OSError, ValueError):
    ok += 1
print(ok, "module checks passed")

# ======================================================================== the app (stubbed tkinter)
__file__ = os.path.join(ROOT, "tests", "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
a = m.App()
a.clog.enabled = False
a.vars["pb_stage"].set(""); a.vars["build_code"].set(""); a.vars["pb_extra"].set("[]"); a.vars["pb_file"].set("")
check(hasattr(a, "pb_box") and "_build_pb_card" in inspect.getsource(m.App._build_guide_tab), "My build card on the planner")
# what it takes, and where to get it, said on the card before anything is pasted
check(m.PB_HELP.startswith("Takes a Path of Building 2 code or a pobb.in link") and "Mobalytics" in m.PB_HELP
      and "Paste item" in m.PB_HELP and "Import/Export Build, click Generate, then Copy" in m.PB_HELP
      and "click Generate there and copy that code" in m.PB_HELP, m.PB_HELP)
src_card = inspect.getsource(m.App._build_pb_card)
check(src_card.count("PB_HELP") >= 2, "help shown on the card and in the button's (i)")
a._clip_get = lambda: "Just some words"
a._pb_paste()
check("pobb.in" in a.pb_note.config.call_args_list[-1][1]["text"], "anything else: says what it takes")
a._clip_get = lambda: encode(XML)
a._pb_paste()
check(a.pb and [s.title for s in a.pb.stages] == ["Campaign", "Early maps", "Late maps"], "pasted code loads")
check(a.vars["build_code"].get() == encode(XML), "remembered with the Build page's code")
check(a.vars["pb_stage"].get() == "Early maps" and len(a.pb_tiles) == 4, (a.vars["pb_stage"].get(), len(a.pb_tiles)))
a._pb_stage("Late maps")
check(a.vars["pb_stage"].get() == "Late maps" and len(a.pb_tiles) == 2, "stage tab switches the items (+ the tree's jewel)")
a._pb_stage("Early maps")
# a link: fetched in the background on the click, then loaded
calls = []
m.PC.fetch_code = lambda url, ver, **k: (calls.append(url), encode(XML))[1]
a._clip_get = lambda: "https://pobb.in/sQ7kR2xV"
a._pb_thread = lambda fn: fn()
a.after = lambda ms, fn=None, *args: fn(*args) if fn else None
a._pb_paste()
check(calls == ["https://pobb.in/sQ7kR2xV/raw"] and a.pb, calls)
a._clip_get = lambda: "https://poe.ninja/poe2/builds/x"
a._pb_paste()
check("poe.ninja" in a.pb_note.config.call_args_list[-1][1]["text"], "poe.ninja refused in the app")
# clicking the helmet fills the planner: base, every stat at least as good as the build's, item level for them
a._pb_pick(0)
check(a.vars["g_class"].get() == "Helmets" and a.vars["g_base"].get() == "Gladiatorial Helm", a.vars["g_base"].get())
check(int(a.vars["g_ilvl"].get()) == 82, a.vars["g_ilvl"].get())
rows = json.loads(a.vars["g_targets"].get())
check(len(rows) == 6 and {r["family"]: r.get("floor") for r in rows}["IncreasedLife"] == 2
      and all(r["group"] == "Must have" for r in rows), rows)
ch = a.guide_chosen()
check(len(ch) == 6 and {f.family: d for f, d, g in ch}["IncreasedLife"] == 2, [(f.family, d) for f, d, g in ch])
# the planner's depth follows the floor when the item level changes (T2 life at item level 60 = only T2 allowed)
a.vars["g_ilvl"].set(60)
check({f.family: d for f, d, g in a.guide_chosen()}["IncreasedLife"] == 1, "depth from the floor at item level 60")
a.vars["g_ilvl"].set(82)
check(a.pb_sel == 0, "picked tile remembered")
# a unique isn't crafted: clicking it says so and leaves the planner alone
before = a.vars["g_targets"].get()
a._pb_pick(2)
check(a.vars["g_targets"].get() == before, "unique doesn't change the planner")
# remembered across a restart: the next start loads the build and the stage again
a2 = m.App(); a2.clog.enabled = False
a2._pb_restore()
check(a2.pb and a2.vars["pb_stage"].get() == "Early maps", "build remembered")

# ---- "Add as another stage": paste a second code, name it, it becomes its own tab; remembered; removable
a.vars["pb_extra"].set("[]")
a._pb_load(encode(XML))
n0 = len(a.pb.stages)
a._clip_get = lambda: encode(XML.replace('<ItemSet id="1" title="Campaign">', '<ItemSet id="1" title="Default">'))
a._pb_add()
check(a.pb_pending and a.pb_name.get() == "Level 94", ("asks a name, suggests the build's level", a.pb_name.get()))
a.pb_name.set("Bossing")
a._pb_add_confirm()
check(len(a.pb.stages) == n0 + 3 and a.vars["pb_stage"].get().startswith("Bossing"), [s.title for s in a.pb.stages])
check(json.loads(a.vars["pb_extra"].get())[0]["title"] == "Bossing", "remembered")
a3 = m.App(); a3.clog.enabled = False; a3.pb = None
a3._pb_restore()
check(a3.pb and len(a3.pb.stages) == n0 + 3, "added stages come back after a restart")
a._pb_stage(a.pb.stages[-1].title)
a._pb_remove_stage()
check(len(a.pb.stages) == n0 and json.loads(a.vars["pb_extra"].get()) == [], "added stages can be removed")
a._pb_stage("Early maps")
a._pb_remove_stage()
check(len(a.pb.stages) == n0, "the build's own stages aren't removed")
# a new build (Paste) starts over without the added stages
a._clip_get = lambda: encode(XML.replace('<ItemSet id="1" title="Campaign">', '<ItemSet id="1" title="Default">'))
a._pb_add(); a.pb_name.set("Extra"); a._pb_add_confirm()
a._clip_get = lambda: encode(XML)
a._pb_paste()
check(json.loads(a.vars["pb_extra"].get()) == [] and len(a.pb.stages) == n0, "Paste = a new build")

# ---- "Load build file": Mobalytics' zip (or a .build); remembered; the (i) says where to get it
check(m.BUILD_FILE_HELP.startswith("Mobalytics") and "Download Build File" in m.BUILD_FILE_HELP
      and "BuildPlanner" in m.BUILD_FILE_HELP, m.BUILD_FILE_HELP)
check("BUILD_FILE_HELP" in inspect.getsource(m.App._build_pb_card) and "_pb_load_file" in inspect.getsource(m.App._build_pb_card),
      "the button and its (i) on the card")
a._pb_ask_file = lambda: zp
a._pb_load_file()
check(a.pb and [st.title for st in a.pb.stages] == ["Campaign", "Early Maps"] and a.vars["pb_file"].get() == zp,
      "loaded from the zip and remembered")
check(a.vars["pb_stage"].get() == "Campaign" and len(a.pb_tiles) == 2, (a.vars["pb_stage"].get(), len(a.pb_tiles)))
a._pb_pick(1)
check(a.vars["g_base"].get() == "Gladiatorial Helm" and len(json.loads(a.vars["g_targets"].get())) == 3, "plans a file's item")
a4 = m.App(); a4.clog.enabled = False; a4.pb = None
a4._pb_restore()
check(a4.pb and [st.title for st in a4.pb.stages] == ["Campaign", "Early Maps"], "the file comes back after a restart")
a._pb_ask_file = lambda: ""
a._pb_load_file()
check(a.pb and a.vars["pb_file"].get() == zp, "cancelling the file picker changes nothing")
a._pb_ask_file = lambda: os.path.join(d2, "gone.zip")
a._pb_load_file()
check("Couldn't read" in a.pb_note.config.call_args_list[-1][1]["text"], "a bad file says so")
a._clip_get = lambda: encode(XML)
a._pb_paste()
check(a.vars["pb_file"].get() == "" and a.pb.cls == "Warbringer", "Paste replaces the file build")
a._pb_forget()
check(a.pb is None and a.vars["build_code"].get() == "", "forget build")
print(ok, "checks passed")
