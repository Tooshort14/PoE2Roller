# One name in the game can cover several tiers ("of the Hunt" is +1 and +2 to Projectile Skills) or several stats ("Ulaman's",
# "Medved's", "Fecund"). A run may only stop for the one that was picked, and Item check has to say which one it is.
# A player found it on 2026-12-23: he picked T1 Projectile Skills (+2) and the run stopped at +1.
# Run: python tests/smoke_names.py
import os, re, queue
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
AX = m.AX
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1

a = m.App()
a.clog.enabled = False
D, P, X = a.affixes, a.pool, a.extra
names = {**X.names, **P.rune_names}
T1, T12 = ("T1",), ("T1", "T2")
hit = lambda fam, tiers, text: bool(AX.check_item([AX.Target(fam, tiers)], text, D)[1])
seen_mods = lambda text: AX.analyze_item(text, D, P, X)["mods"]
def fam(cls, words, **kind):
    """The one stat of this item type with these words in it (or these words exactly)."""
    got = [f for f in D.families(cls, essence=True) if words in f.label() and all(bool(getattr(f, k)) == v for k, v in kind.items())]
    got = [f for f in got if f.label() == words] or got
    check(len(got) == 1, (cls, words, [f.label() for f in got]))
    return got[0]

# ---- 1. the player's gloves ----
GLOVES = """Item Class: Gloves
Rarity: Rare
Pandemonium Nails
Sirenscale Gloves
--------
Quality: +24% (augmented)
Energy Shield: 67 (augmented)
--------
Requires: Level 80, 101 Int
--------
Sockets: S 
--------
Item Level: 82
--------
Can roll Marksman modifiers (rune)
--------
{ Fractured Suffix Modifier "of Archaeology" (Tier: 1) }
15(15-18)% increased Rarity of Items found
{ Fractured Suffix Modifier "of the Ice" (Tier: 2) — Elemental, Cold, Resistance }
+36(36-40)% to Cold Resistance
{ Suffix Modifier "of the Hunt" (Tier: 2) }
+1 to Level of all Projectile Skills
--------
Fractured Item"""
PLUS2 = GLOVES.replace('"of the Hunt" (Tier: 2)', '"of the Hunt" (Tier: 1)').replace("+1 to Level", "+2 to Level")
no_tier = lambda text: re.sub(r" \(Tier: \d\)", "", text)
no_heads = lambda text: re.sub(r"(?m)^\{.*\n", "", AX.plain_line(text))
proj = fam("Gloves", "Level of all Projectile Skills")
for how in (lambda t: t, no_tier, no_heads):                            # as the game copies it; without tiers; without headers
    check(not hit(proj, T1, how(GLOVES)), ("T1 is +2: +1 isn't it", how(GLOVES)))
    check(hit(proj, T1, how(PLUS2)) and hit(proj, T12, how(PLUS2)) and hit(proj, T12, how(GLOVES)), how(PLUS2))
for text, tier, mid in ((GLOVES, 2, "MarksmanInfluenceProjectileSkills1"), (PLUS2, 1, "MarksmanInfluenceProjectileSkills2")):
    for how in (lambda t: t, no_tier):
        row = next(r for r in seen_mods(how(text)) if r["name"] == "of the Hunt")
        check((row["tier"], row["tiers"], row["mid"]) == (tier, 2, mid), row)

# ---- 2. every mod in the game, on an item of its own, against every pick that shares its name or a line ----
def rolled(stat, top=False):
    return re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", lambda g: f"{g[1 + top]}({g[1]}-{g[2]})", stat)
def one_mod(cls, base, side, name, tier, stat, rune="", head=True):
    return (f"Item Class: {cls}\nRarity: Rare\nX\n{base}\n--------\nItem Level: 82\n--------\n"
            + (f"Can roll {P.runes[rune]['kind']} modifiers (rune)\n--------\n" if rune else "")
            + (f'{{ {side} Modifier "{name}"' + (f" (Tier: {tier})" if tier else "") + " }\n" if head else "")
            + "\n".join(stat.split(" / ")))
def as_good(stat, low):
    """Is this rolled stat at least the lowest roll of another version of it?"""
    return AX.words(stat) == AX.words(low) and all(
        v >= lo for a_, b_ in zip(stat.split(" / "), low.split(" / ")) for v, (lo, _hi) in zip(AX.item_values(a_), AX.data_slots(b_)))
count = {"items": 0, "yes": 0, "no": 0, "souls": 0}
for cls in sorted(P.data):
    by = {}                                                             # what a mod can be confused with
    for f in D.families(cls, essence=True):
        for r in f.rows(T12):
            for key in [("name", f.affix, r["Affix name"])] + [("line", f.affix, w) for w in AX.words(r["Mod"])]:
                by.setdefault(key, {})[id(f)] = f
    done = set()
    for base in P.variants(cls):
        sources = [("", P.data[cls][base], "")] + [("", P.with_rune(cls, base, r), r) for r in P.runes_for(cls)]
        sources += [("souls", X.desecrated_pool(cls, base), "")]
        sources += [("blood", {"suffix": [x[:5] for x in X.blood_pool(cls, base) or []]}, "")]
        for source, pool, rune in sources:
            for kind in ("prefix", "suffix"):
                ladder = {}
                for x in pool.get(kind, []):
                    ladder.setdefault(x[0], []).append(x)
                for family, rows in ladder.items():
                    for n, x in enumerate(sorted(rows, key=lambda x: -x[2]), 1):
                        if (kind, x[1], n) in done:
                            continue
                        done.add((kind, x[1], n))
                        (name, stat), side = names[x[1]][:2], kind.title()
                        if not name:
                            continue                                    # tablets: the game shows no name for these
                        count["items"] += 1
                        near = {**by.get(("name", side, name), {})}
                        for w in AX.words(stat):
                            near.update(by.get(("line", side, w), {}))
                        for top in (True,) if re.search(r"\(-\d+-\d", stat) else (False, True):    # below 0 the game says "reduced"
                            text = rolled(stat, top)
                            for tier in (n, None):
                                item = one_mod(cls, base, side, name, tier, text, rune)
                                for f in near.values():
                                    if f.essence:
                                        continue                        # section 5
                                    for tiers in (T1, T12):
                                        mine = f.rows(tiers)
                                        want = any(r["Mod ID"] == x[1] or (r["Affix name"], r["Mod"]) == (name, stat) for r in mine)
                                        if not want and source == "souls" and any(as_good(text, r["Mod"]) for r in mine):
                                            want = True                 # its own version of the stat, and no worse
                                            count["souls"] += 1
                                        if tier is None and not want and f.family == family and any(as_good(text, r["Mod"]) for r in mine):
                                            continue                    # no tier shown and a number two tiers share
                                        check(hit(f, tiers, item) == want, (f.affix, f.family, f.label(), tiers, "want", want, item))
                                        count["yes" if want else "no"] += 1
                                        if tier is None and any(r["Mod ID"] == x[1] for r in mine):
                                            check(hit(f, tiers, no_heads(item)), ("without headers", f.family, tiers, item))
                                if source != "blood":
                                    row = seen_mods(item)[0]
                                    same = names[row["mid"]][:2] == [name, stat] if row.get("mid") else False
                                    check(same or tier is None and row["family"] == family, (cls, x[1], row, item))
check(count["items"] > 6500 and count["yes"] > 20000 and count["no"] > 100000 and count["souls"] > 40, count)

# ---- 3. the ones players meet, written out ----
def item(cls, side, name, tier, *lines):
    return f'Item Class: {cls}\nRarity: Rare\nX\nY\n--------\nItem Level: 82\n--------\n{{ {side} Modifier "{name}" (Tier: {tier}) }}\n' + "\n".join(lines)
life = fam("Belts", "+# to maximum Life")                                # "Fecund" is T1 Life and T3 flask charges
check(hit(life, T1, item("Belts", "Prefix", "Fecund", 1, "+150(150-174) to maximum Life")), "T1 Life on a belt")
check(not hit(life, T1, item("Belts", "Prefix", "Fecund", 3, "Flasks gain 0.45(0.43-0.48) charges per Second")), "flask charges aren't Life")
spirit = fam("Body Armours", "#% increased Armour / +# to Spirit")        # Medved's Tending: 16 prefixes called "Medved's"
check(hit(spirit, T1, item("Body Armours", "Prefix", "Medved's", 1, "30(6-52)% increased Armour", "+20(1-24) to Spirit")), "Armour + Spirit")
for how in (lambda t: t, no_tier, no_heads):
    check(not hit(spirit, T1, how(item("Body Armours", "Prefix", "Medved's", 1, "30(6-52)% increased Armour", "+20(7-57) to maximum Mana"))),
          "Armour + Mana is another stat")
# with such a prefix fractured, a run has to know which one it is: it keeps out the stats of its own mod group, and only those.
# "+# to maximum Mana" is a line of two of them: the hybrid (group of "% increased Armour, + Life") and "+ Life, + Mana" (Life's)
KEPT = ("Item Class: Body Armours\nRarity: Rare\nX\nWarlord Cuirass\n--------\nItem Level: 82\n--------\nCan roll Soul modifiers (rune)\n"
        '--------\n{ Fractured Prefix Modifier "Medved\'s" (Tier: 1) }\n%s\n{ Prefix Modifier "Bloated" (Tier: 6) }\n+130(120-139) to maximum Mana\n'
        "--------\nFractured Item")
hybrid, both = "30(6-52)% increased Armour\n+40(7-57) to maximum Mana", "+90(19-189) to maximum Life\n+90(19-189) to maximum Mana"
flat, mixed = fam("Body Armours", "+# to maximum Life"), fam("Body Armours", "#% increased Armour / +# to maximum Life")
shut = lambda lines, f: (a._cant_reach(None, [AX.Target(f, T1)], 1, KEPT % lines) or [""])[0]
check([shut(hybrid, mixed), shut(hybrid, flat)] == ["BLOCKED", ""], ("Armour + Mana stays", shut(hybrid, mixed), shut(hybrid, flat)))
check([shut(both, mixed), shut(both, flat)] == ["", "BLOCKED"], ("Life + Mana stays", shut(both, mixed), shut(both, flat)))
# "Leech Life 20% faster" and "... slower" are two stats, not two tiers of one: both are in the list, and either tier number is fine
leech = {w: fam("Gloves", "/ Leech Life #% " + w) for w in ("faster", "slower")}
check(all(f.count == 1 and not f.text("T2") for f in leech.values()), leech)
for w, f in leech.items():
    for n in (1, 2):
        text = item("Gloves", "Suffix", "of Decay", n, "Leech 9(8-12)% of Physical Attack Damage as Life", f"Leech Life 20(15-25)% {w}")
        for how in (lambda t: t, no_heads):
            check([hit(leech[x], T1, how(text)) for x in leech] == [x == w for x in leech], how(text))
# saved while they were one: T1 was slower and T2 faster, so "T1 or T2" becomes both picks. Saved again it says T1, so that
# taking "faster" off lasts
was = {"cls": "Gloves", "affix": "Suffix", "family": "decay:LeechAndLeechSpeed"}
load = lambda tiers: [(t.family.label()[-6:], t.tiers) for t in a._load_targets([dict(was, tiers=tiers)])]
check(load(["T1"]) == [("slower", T1)] and load(["T1", "T2"]) == [("slower", T1), ("faster", T1)], (load(["T1"]), load(["T1", "T2"])))
check(AX.Target(leech["slower"], T12).to_json()["tiers"] == ["T1"] and AX.Target(proj, T12).to_json()["tiers"] == ["T1", "T2"], "only tiers it has")
# the stash search says when a lower tier rolls as high: Dodge Roll distance +0.4 is in both tiers of the rune's stat
dodge = fam("Boots", "metres to Dodge Roll distance", desecrated=False)
check(P.tiers_of(dodge) == ["TimeInfluenceDodgeRoll2", "TimeInfluenceDodgeRoll1"], P.tiers_of(dodge))
# a crossbow's +2 Grenade cooldown uses are T1 on most bases and T2 on a Trarthan Cannon. The list shows +2 as T1, so it counts there too
uses = fam("Crossbows", "Grenade Skills have", desecrated=False)
check([hit(uses, T1, item("Crossbows", "Suffix", nm, 2, line)) for nm, line in (
    ("of Ordnance", "Grenade Skills have +2 Cooldown Uses"), ("of Stockpiling", "Grenade Skills have +1 Cooldown Use"))] == [True, False],
    "the number shown in the list decides")
# the tier number has a say only where T1 and T2 share a name with different numbers: the rune stats of boots, gloves and helmets.
# (Many jewel stats have one tier and other numbers on Time-Lost jewels: whatever the game calls that tier, the name is enough)
shared = [(c, f) for c in D.classes for f in D.families(c) if f.one_name()]
check(len(shared) == 42 and all(f.rune and c in ("Boots", "Gloves", "Helmets") for c, f in shared), (len(shared), {(c, f.rune) for c, f in shared}))
two = next(f for f in D.families("Jewels") if f.count == 1 and len({r["Mod"] for r in f.rows(T1)}) > 1)
check(hit(two, T1, item("Jewels", two.affix, two.rows(T1)[0]["Affix name"], 2, *rolled(two.text("T1")).split(" / "))), two.rows(T1))
# the Well of Souls: every mod of a lord has one name, and its version of a stat can be better or worse than the orbs' tiers
glory = fam("Amulets", "chance for Skills to retain 40% of Glory on use", desecrated=True)
check(hit(glory, T1, item("Amulets", "Prefix", "Ulaman's", 1, "20(15-25)% chance for Skills to retain 40% of Glory on use")), "the pick")
check(not hit(glory, T1, item("Amulets", "Prefix", "Ulaman's", 1, "15(15-25)% increased Attack Damage while on Low Life")), "another of Ulaman's")
trap, fork = fam("Traps", "to Trap Limit"), fam("Staves", "chance for Spell Skills to fire 2 additional Projectiles")
worse = item("Traps", "Suffix", "of Ulaman", 1, "+1 to Trap Limit")                         # the orbs' T1 is +2, T2 is +1
better = item("Staves", "Suffix", "of Ulaman", 1, "30(25-35)% chance for Spell Skills to fire 2 additional Projectiles")    # T1 is 16-20%
check([hit(trap, T1, worse), hit(trap, T12, worse), hit(fork, T1, better)] == [False, True, True], "its numbers decide")
# Bloodmarks: all 127 are "of Blood"; one of them has a minus sign
storm = fam("Rings", "Enemies in your Storms have", bloodforged=True)
check(hit(storm, T1, item("Rings", "Suffix", "of Blood", 1, "Enemies in your Storms have -20(-25--15)% to all Elemental Resistances")), "the pick")
check(not hit(storm, T1, item("Rings", "Suffix", "of Blood", 1, "Warcries inflict Blind")), "another Bloodmark stat")
# the game writes this behind a line without a number (real items: "Cannot be Frozen — Unscalable Value")
blind = fam("Amulets", "Warcries inflict Blind", bloodforged=True)
check([hit(blind, T1, item("Amulets", "Suffix", "of Blood", 1, l + " — Unscalable Value")) for l in ("Warcries inflict Blind", "Grants Skill: Impurity")]
      == [True, False], "Unscalable Value isn't part of the stat")
# an essence stat: the app doesn't know the name the game gives it, so the tier number and the exact lines count, as before
ess = next(f for f in D.families("Amulets", essence=True) if f.essence and " / " not in f.text("T1"))
check(hit(ess, T1, item("Amulets", ess.affix, "Essences", 1, rolled(ess.text("T1")))), ess.text("T1"))

# ---- 4. runs in a fake game ----
HEAD = GLOVES[:GLOVES.index("{ Suffix")]                                 # the player's gloves without the rolled suffix
plus = {n: '{ Suffix Modifier "of the Hunt" (Tier: %d) }\n+%d to Level of all Projectile Skills\n' % (3 - n, n) for n in (1, 2)}
other = '{ Prefix Modifier "Hale" (Tier: 9) }\n+12(10-14) to maximum Life\n'
ORB, AUG, SPOT, a._sleep = (10, 20), (30, 40), (300, 400), lambda ms: None
class Rolls:
    """A stack of orbs and one item (Chaos spam) or a row of bases: every orb brings the next roll."""
    def __init__(s, now, rolls=(), bases=()):
        s.now, s.rolls, s.bases, s.held, s.used, s.at = now, list(rolls), [list(b) for b in bases], "", 0, (0, 0)
        s.on = [[] for _ in s.bases]
    def base(s):
        return (s.at[0] - 100) // 50 if s.bases and s.at[1] == 500 else None
    def click(s, b):
        if b == "right":
            s.held = {ORB: "Orb of Transmutation" if s.bases else "Chaos Orb", AUG: "Orb of Augmentation"}.get(s.at, "")
        elif s.held:
            i, s.held, s.used = s.base(), "", s.used + 1
            if i is None:
                s.now = s.rolls.pop(0)
            else:
                s.on[i].append(s.bases[i].pop(0))
    def copy(s):
        i = s.base()
        if s.at in (ORB, AUG):
            name = "Orb of Augmentation" if s.at == AUG else "Orb of Transmutation" if s.bases else "Chaos Orb"
            clip["t"] = f"Item Class: Stackable Currency\nRarity: Currency\n{name}\n--------\nStack Size: 20/20\n"
        elif i is not None:
            clip["t"] = (HEAD.split("{ Fractured")[0].replace("Rarity: Rare\nPandemonium Nails", "Rarity: " + ("Magic" if s.on[i] else "Normal"))
                         + "".join(s.on[i]))
        else:
            clip["t"] = HEAD + s.now
pg.moveTo = lambda x, y, **k: setattr(GAME, "at", (x, y))
def after(work):
    while not a.q.empty():
        a.q.get_nowait()
    a.stop_event.clear(); a.pause_event.clear()
    work()
    out = []
    while not a.q.empty():
        out.append(a.q.get_nowait())
    return out
def chaos(tiers, now, *rolls):
    global GAME
    GAME = Rolls(now, rolls)
    cfg = dict(orb_x=ORB[0], orb_y=ORB[1], item_x=SPOT[0], item_y=SPOT[1], max_chaos=len(rolls), stall_limit=3, action_ms=0, copy_ms=0,
               need=1, dry_run=False)
    done = next(x for x in after(lambda: a._run(cfg, [AX.Target(proj, tiers)])) if x[0] == "done")
    return done[2], GAME.used
check(chaos(T1, other, plus[1], other, plus[2], other) == ("MATCH FOUND", 3), "goes past +1 and stops at +2")
check(chaos(T1, plus[1], other, plus[2]) == ("MATCH FOUND", 2), "+1 at the start isn't a match")
check(chaos(T12, other, other, plus[1], plus[2]) == ("MATCH FOUND", 2), "T1 or T2 stops at +1")
check(chaos(T1, plus[2]) == ("MATCH FOUND", 0), "+2 at the start: nothing used")
def bases(tiers, *rolls):
    global GAME
    GAME = Rolls("", bases=rolls)
    cfg = dict(trans_stacks=[ORB], aug_stacks=[AUG], ta_max_bases=60, action_ms=0, copy_ms=0, mode="inventory", use_aug=True, stop_on_hit=True,
               need=1, dry_run=False, cells=[(0, i, 100 + 50 * i, 500) for i in range(len(rolls))])
    out = after(lambda: a._ta_run(cfg, [AX.Target(proj, tiers)]))
    return [x[2] for x in out if x[0] == "cell" and x[3] == "hit"], next(x for x in out if x[0] == "ta_done")[1]
check(bases(T1, [plus[1], other], [other, plus[2]], [plus[2]]) == ([1], "HIT"), "Transmute & Augment: +1 on the first base isn't it")
check(bases(T12, [plus[1], other], [plus[2]]) == ([0], "HIT"), "T1 or T2: the first base")
def route(tiers, now, *rolls):
    global GAME
    GAME = Rolls(now, rolls)
    cfg = dict(action_ms=0, copy_ms=0, verify_ms=0, max_total=len(rolls), need=1, dry_run=False, pos={"Item": SPOT, "Chaos Orb": ORB})
    steps = [{"kind": "Chaos", "tier": "Orb", "omen": "None", "repeat": "Until done", "max": 9}]
    return next(x for x in after(lambda: a._pl_run(cfg, steps, [AX.Target(proj, tiers)])) if x[0] == "pl_done")[1], GAME.used
check(route(T1, other, plus[1], plus[2]) == ("MATCH FOUND", 2), "the Craft planner's run too")
print(ok, "checks passed")
