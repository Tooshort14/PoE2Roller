# How many mods an item can hold, on every page that counts open slots: a rare has 3 prefixes and 3 suffixes, a jewel
# or tablet 2 and 2, and 13 amulet and ring bases say otherwise themselves ("+1 Prefix Modifier allowed"). Item check,
# Stash scanner, Craft odds window, Appraise, Craft planner, Custom route and the build import. Stubbed tkinter.
# Run: python tests/smoke_slots.py
import os, random, re
from types import SimpleNamespace as NS
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__, encoding="utf-8").read().split("a=m.App()")[0])
import poe2_affixes as AX, poe2_appraise as AP, poe2_guide as G, poe2_overlay as OV, poe2_pobcraft as PC, poe2_tools as TL
ok = 0


def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1


a = m.App()
a.clog.enabled = False
a._save_config = lambda *x, **k: None
a.icons = NS(get=lambda name: None, ask=lambda names, done: None)       # no downloads in tests
a._g_load_prices = lambda: None                                         # and no prices from poe.ninja
POOL, NAMES = a.pool, a.extra.names


def mods_of(cls, base, side, n, skip=()):
    """n pool mods of this side, each of its own group."""
    out, used = [], set(skip)
    for x in POOL.data[cls][base][side]:
        if len(out) < n and x[1] in NAMES and not (set(x[4]) & used):
            out.append(x)
            used |= set(x[4])
    check(len(out) == n, f"enough {side}es on {base}")
    return out


def text(cls, base, rarity, npre, nsuf, implicit="", extra=()):
    """What the game copies for an item with that many prefixes and suffixes."""
    pre = mods_of(cls, base, "prefix", npre)
    suf = mods_of(cls, base, "suffix", nsuf, {g for x in pre for g in x[4]})
    out = [f"Item Class: {cls}", f"Rarity: {rarity}"] + (["Test Name"] if rarity == "Rare" else []) + [base, "--------",
           "Item Level: 82", "--------"] + ([implicit, "--------"] if implicit else [])
    for side, ms in (("Prefix", pre), ("Suffix", suf)):
        for x in ms:
            out += [f'{{ {side} Modifier "{NAMES[x[1]][0]}" }}'] + NAMES[x[1]][1].split(" / ")
    return "\n".join(out + list(extra)) + "\n"


DUSK = "{ Implicit Modifier }\n+1 Prefix Modifier allowed\n-1 Suffix Modifier allowed"
ABSENT = "{ Implicit Modifier }\n-1 Prefix Modifier allowed\n-1 Suffix Modifier allowed"
READ = lambda t: AX.analyze_item(t, a.affixes, POOL, a.extra)
ONE = lambda cls, base: POOL.data[cls][base]

# ---- Item check: the open slots of a copied item
for cls, base, rar, npre, nsuf, imp, want in (
        ("Jewels", "Ruby", "Rare", 2, 2, "", (0, 0)), ("Jewels", "Ruby", "Rare", 1, 2, "", (1, 0)),
        ("Jewels", "Ruby", "Magic", 1, 0, "", (0, 1)), ("Rings", "Sapphire Ring", "Rare", 3, 2, "", (0, 1)),
        ("Rings", "Dusk Ring", "Rare", 3, 2, DUSK, (1, 0)), ("Amulets", "Absent Amulet", "Rare", 2, 2, ABSENT, (0, 0)),
        ("Rings", "Dusk Ring", "Rare", 3, 2, "", (1, 0))):       # the implicit in another language: the base says it
    info = READ(text(cls, base, rar, npre, nsuf, imp))
    check(len(info["mods"]) == npre + nsuf and all(r["tier"] for r in info["mods"]), ("all mods known", base, info["mods"]))
    check((info["open"]["prefix"], info["open"]["suffix"]) == want, (base, rar, npre, nsuf, info["open"], want))
    check(info["open"]["cap"], "there's an Open line")
check(READ(text("Jewels", "Ruby", "Normal", 0, 0))["open"]["cap"] == 0, "a white item has no Open line")
# Potent Liquid Contempt puts "+1 Suffix Modifier allowed" on a jewel as one of its prefixes, crafted and fractured
# (poe2db "Crafted Modifiers")
CONTEMPT = ['{ Fractured Crafted Prefix Modifier "Test" }', "+1 Suffix Modifier allowed"]
more = READ(text("Jewels", "Ruby", "Rare", 1, 2, "", CONTEMPT))
check(more["slots"] == (2, 3) and (more["open"]["prefix"], more["open"]["suffix"]) == (0, 1), (more["slots"], more["open"]))
check(READ(text("Rings", "Dusk Ring", "Magic", 1, 0, DUSK))["slots"] == (4, 2), "what it holds as a rare")

# ---- Craft odds window and "What can still roll"
full = READ(text("Jewels", "Ruby", "Rare", 2, 2))
item, one = OV.item_from(full, ONE("Jewels", "Ruby")), ONE("Jewels", "Ruby")
check(not OV.check(item, "Exalted")[0], "a full jewel takes no Exalted Orb")
check(OV.check(item, "Chaos")[0] and OV.outcomes(item, one, 82, "Chaos", "Orb", None, NAMES)["ok"], "but a Chaos Orb")
sr = OV.still_roll(item, one, 82, NAMES)
check(sr["open"] == {"prefix": 0, "suffix": 0} and sr["adds_with"][0] == "Chaos", (sr["open"], sr["adds_with"]))
half = OV.item_from(READ(text("Jewels", "Ruby", "Rare", 2, 1)), one)
r = OV.outcomes(half, one, 82, "Exalted", "Orb", None, NAMES)
check(r["ok"] and {x["kind"] for x in r["rows"]} <= {"suffix", "rest"}, "an Exalted Orb adds only what fits")
r = OV.outcomes(half, one, 82, "Exalted", "Orb", "Sinistral Exaltation (prefix)", NAMES)
check(not r["ok"] and r["why"] == "No open prefix", r["why"])
r = OV.outcomes(half, one, 82, "Exalted", "Orb", "Greater Exaltation (2 mods)", NAMES, top=None)
check(abs(sum(x["p"] for x in r["rows"]) - 1) < 1e-9, "room for one of the two mods")
dusk = OV.item_from(READ(text("Rings", "Dusk Ring", "Rare", 3, 2, DUSK)), ONE("Rings", "Dusk Ring"))
r = OV.outcomes(dusk, ONE("Rings", "Dusk Ring"), 82, "Exalted", "Orb", None, NAMES, top=None)
check(r["ok"] and {x["kind"] for x in r["rows"]} == {"prefix"}, "a Dusk Ring's fourth prefix")
swap = OV.outcomes(OV.item_from(READ(text("Jewels", "Ruby", "Magic", 1, 1)), one), one, 82, "Regal", "Orb", None, NAMES)
check(swap["ok"], "Regal on a magic jewel")
ess = {"Perfect Essence of Test": {"on": "rare", "tier": "Perfect", "classes": {"Jewels": [
    ["prefix", "NewMod", "NewFamily", 1, ["NewGroup"], "text"]]}}}
pre_hit = {o["omen"]: h for o, h in OV.essence_options(item, one, "Jewels", ess, [{"NewMod"}], 1)}
check(set(pre_hit) == {None, "Sinistral Crystallisation (removes a prefix)"}, ("both prefixes are taken", pre_hit))

# the window itself: how many of how many, per side
said, real_label = [], m.tk.Label


def Label(*x, **k):
    said.append(str(k.get("text", "")))
    return real_label(*x, **k)


m.tk.Label = Label
for cls, base, rar, npre, nsuf, imp, want in (
        ("Jewels", "Ruby", "Rare", 2, 1, "", ["2 of 2  ·  full", "1 of 2  ·  1 open"]),
        ("Rings", "Dusk Ring", "Rare", 3, 2, DUSK, ["3 of 4  ·  1 open", "2 of 2  ·  full"]),
        ("Rings", "Sapphire Ring", "Rare", 3, 1, "", ["3 of 3  ·  full", "1 of 3  ·  2 open"]),
        ("Jewels", "Ruby", "Magic", 1, 1, "", ["1 of 2  ·  1 open"] * 2)):         # a Regal Orb makes it rare
    t = text(cls, base, rar, npre, nsuf, imp)
    del said[:]
    m.CraftOverlay(a, t, READ(t), ONE(cls, base))
    check([x for x in said if " of " in x and ("open" in x or "full" in x)][:2] == want, (base, rar, said))

# ---- Custom route: the simulation and the run in the game
st = TL.item_state(text("Jewels", "Ruby", "Rare", 2, 2))
check(TL.can_use({"kind": "Exalted"}, st) == (False, "the item already has 4 mods"), TL.can_use({"kind": "Exalted"}, st))
st = TL.item_state(text("Jewels", "Ruby", "Rare", 2, 1))
check(TL.can_use({"kind": "Exalted"}, st)[0] and not TL.can_use({"kind": "Exalted", "omen": "Sinistral Exaltation (prefix)"},
                                                                   st)[0], "one open suffix")
st = TL.item_state(text("Rings", "Dusk Ring", "Rare", 3, 2, DUSK))
check(TL.can_use({"kind": "Exalted", "omen": "Sinistral Exaltation (prefix)"}, st)[0], "a Dusk Ring's fourth prefix")
check(TL.can_use({"kind": "Exalted"}, TL.item_state(text("Rings", "Sapphire Ring", "Rare", 3, 3)))
      == (False, "the item already has 6 mods"), "a normal ring")
fam = a.affixes.families("Jewels")[0]
steps = [{"kind": "Transmutation"}, {"kind": "Augmentation"}, {"kind": "Regal"}] + [{"kind": "Exalted"}] * 4
for cls, base in (("Jewels", "Ruby"), ("Rings", "Dusk Ring"), ("Rings", "Penumbra Ring"), ("Rings", "Sapphire Ring")):
    slots = POOL.slots(cls, base)
    P = TL.Planner(ONE(cls, base), [], 1, 82, a.extra.desecrated_pool(cls, base), seed=1, slots=slots)
    for _ in range(40):
        it = P.start_item(None)
        for s in steps:
            P.apply(it, s)
        got = tuple(sum(1 for x in it["mods"] if x[5] == k) for k in ("prefix", "suffix"))
        check(got == slots, (base, "ends full", got, slots))
        check(not P.apply(it, {"kind": "Desecrate"}), "no bone on a full item")

# ---- Craft planner: the rules and the route
jp = G.Pool(ONE("Jewels", "Ruby"), 82, slots=POOL.slots("Jewels", "Ruby"))
check(jp.slots == {"prefix": 2, "suffix": 2} and G.Pool(ONE("Rings", "Sapphire Ring"), 82).slots == {"prefix": 3, "suffix": 3},
      "a pool knows its base's slots")
S = G.Sim(jp, random.Random(2))
it = G.new_item()
for k in ("Transmutation", "Augmentation", "Regal", "Exalted", "Exalted", "Exalted"):
    used = S.apply(it, {"use": k})
check(len(it["mods"]) == 4 and not used and G.open_sides(it, jp) == [], "a rare jewel is full with 4 mods")
check(not S.apply(it, {"use": "Desecrate"}), "no bone on a full jewel")
new = ("prefix", ("NewFamily", "NewMod", 1, 1, ("NewGroup",)))
for _ in range(30):
    x = G.clone(it)
    check(S.apply(x, {"use": "PerfectEssence", "essence": new}) and any(q[1] == "NewMod" for q in x["mods"])
          and sum(1 for q in x["mods"] if q[5] == "prefix") == 2, "an essence replaces a mod of its own full side")
wants = [G.make_want(jp, side, x[0], 99) for side in ("prefix", "suffix") for x in mods_of("Jewels", "Ruby", side, 2)]
pol = G.Policy(G.Goal([(2, wants[:2]), (2, wants[2:])]), jp, {"omens": True, "rtier": "Orb"}, None, "Jewels")
x = G.new_item()
x["rarity"] = "rare"
junk = next(q for q in ONE("Jewels", "Ruby")["prefix"] if q[1] not in pol.goal.all_ids
            and not (set(q[4]) & {g for w in wants for g in w.groups}))
x["mods"] = [tuple(jp.by_id[sorted(wants[0].ids)[0]][1]) + ("prefix",), tuple(junk) + ("prefix",)]
step, act, _why = pol.next_action(x)
check(step == "exalt_suffix" and act.get("two"), ("two suffixes first", step, act))
x["mods"] += [tuple(jp.by_id[sorted(w.ids)[0]][1]) + ("suffix",) for w in wants[2:]]
check(pol.next_action(x)[0] == "annul_prefix", ("the prefixes are full: junk has to go", pol.next_action(x)[:2]))
# a jewel with Contempt's mod as the start: the third suffix is there, and it stays on a copy of the item
wide = G.item_from_analysis(more, jp)
check(G.open_sides(wide, jp) == ["suffix"] and G.open_sides(G.clone(wide), jp) == ["suffix"], ("Contempt", wide))
third = G.make_want(jp, "suffix", mods_of("Jewels", "Ruby", "suffix", 3)[2][0], 99)
more_goal = G.Policy(G.Goal([(4, [wants[0], wants[2], wants[3], third])]), jp, {"omens": True}, None, "Jewels")
check(more_goal.next_action(wide)[0] == "exalt_suffix", ("the third suffix goes in the open slot", more_goal.next_action(wide)[:2]))
check(G.crafted_on(wide), "its crafted mod counts: no essence on top")
check(S.apply(G.clone(wide), {"use": "Exalted"}), "an Exalted Orb goes on it")
res = G.simulate(pol, runs=60, seed=3)
check(res.done and all(len(i["mods"]) <= 4 for i in getattr(res, "items", [])), "the route finishes")
frac = G.Policy(pol.goal, jp, {"forge": "Forgemark"}, None, "Jewels")
check(frac.next_action(x)[0] == "forge", ("Forgemarks go on a full item: 4 mods here", frac.next_action(x)[:2]))
bonus = G.Policy(G.Goal([(2, wants[:2])]), jp, {}, None, "Jewels")
bonus.bonus = new + (None, "text")
check(not bonus.bonus_room([]), "both prefixes are wanted: no room for an extra one")
check(any("2 prefixes and 2 suffixes" in str(l) for l in G.intro_lines(pol, "Ruby")), "the guide's first lines say so")

# ---- Craft planner page: every pool it makes knows the slots, and more must-haves than fit are refused
a.vars["g_class"].set("Jewels"); a.vars["g_base"].set("Ruby"); a.vars["g_rune"].set("")
check(a._g_pool()[2].slots == {"prefix": 2, "suffix": 2}, "the page's pool")
fams = {(f.affix, f.family): f for f in a.affixes.families("Jewels")}
three = [fams[("Prefix", x[0])] for x in mods_of("Jewels", "Ruby", "prefix", 3) if ("Prefix", x[0]) in fams]
if len(three) == 3:
    a.guide_set("Jewels", [(f, 99, "Must have") for f in three], "Ruby", "", 1)
    a.g_status = mock.MagicMock()
    a._g_find()
    said = [c.kwargs.get("text", "") for c in a.g_status.config.call_args_list]
    check(said and "holds 2" in said[-1], ("three prefixes on a jewel", said))
    # three suffixes: a new jewel can't hold them, your own with Contempt's mod can
    three = [fams[("Suffix", x[0])] for x in mods_of("Jewels", "Ruby", "suffix", 3)]
    a.guide_set("Jewels", [(f, 99, "Must have") for f in three], "Ruby", "", 1)
    a.vars["g_item_text"].set(text("Jewels", "Ruby", "Rare", 1, 2, "", CONTEMPT))
    for start, refused in (("white", True), ("item", False)):
        a.vars["g_start"].set(start)
        a.g_status = mock.MagicMock()
        a._g_find()
        said = [c.kwargs.get("text", "") for c in a.g_status.config.call_args_list]
        check(any("holds 2" in x for x in said) == refused, ("three suffixes from", start, said))
    a.vars["g_start"].set("white")
# the live helper lists the open slots of the item it read
hp = NS(policy=pol, steps=[], res=res, app=a, _step_n=lambda sid: None, how_to=lambda: "", item_box=m.tk.Frame(a),
        next_box=m.tk.Frame(a), route_box=m.tk.Frame(a))
for box in (hp.item_box, hp.next_box, hp.route_box):
    box.winfo_children = lambda: []
for npre, nsuf, want in ((1, 1, 2), (2, 2, 0)):
    info = READ(text("Jewels", "Ruby", "Rare", npre, nsuf))
    del said[:]
    m.GuideHelper._show(hp, G.item_from_analysis(info, jp), info)
    check(said.count("open") == want, ("live helper", npre, nsuf, said))
    # the key that reads it: only Safe listens for the player's own Ctrl+Alt+C (Full said that one, too, until 0.23.0, and nothing happened)
    check(not want or any("on the item again" in x and "F6" in x and "Ctrl+Alt+C" not in x for x in said), ("how to go on", said))
m.tk.Label = real_label

# ---- build import: stats no rare can hold, and a base that really holds four prefixes
M = lambda side: NS(side=side, above=False, other=(), lines=(), fam=NS(groups=()))
plain = NS(rarity="rare", sanctified=False, corrupted=False)
check(any("holds 2" in w for w in PC.warnings(plain, [M("prefix")] * 3, [], slots=(2, 2))), "3 prefixes on a jewel")
check(not PC.warnings(plain, [M("prefix")] * 4, [], slots=(4, 2)), "4 prefixes on a Dusk Ring")
check(any("holds 3" in w for w in PC.warnings(plain, [M("prefix")] * 4, [])), "4 prefixes on another ring")
lines = [(x, frozenset()) for x in ("+130 to maximum Life", "+170 to maximum Mana", "+210 to Evasion Rating",
                                    "+400 to Accuracy Rating")]
ring = NS(mods=lines, mod_ids=[], base="Dusk Ring", rarity="rare", runes=[], sanctified=False)
got = PC.match_item(ring, ONE("Rings", "Dusk Ring"), NAMES, None, POOL.slots("Rings", "Dusk Ring"))
check(len(got[0]) == 4 and not got[1], ("all four prefixes of a Dusk Ring are recognized", lines, len(got[0]), got[1]))
seen = {}
real_match, PC.match_item = PC.match_item, lambda it_, one_, names_, des_=None, slots=None: (seen.update(slots=slots), ([], []))[1]
for base, rar, want in (("Dusk Ring", "rare", (4, 2)), ("Sapphire Ring", "rare", (3, 3)), ("Dusk Ring", "magic", (1, 1))):
    a._pb_cache = {}                           # it goes by the object's id, which Python uses again
    a._pb_info(NS(base=base, rarity=rar, runes=[], mods=[]))
    check(seen["slots"] == want, (base, rar, seen))
PC.match_item = real_match
# ---- the stat that is set as fractured is one of the picked ones: the item has it already
targe = POOL.data["Targes"]["Stratified Targe"]
suffixes = [f for f in a.affixes.families("Targes") if f.affix == "Suffix" and not f.rune
            and AX.target_ids(AX.Target(f, AX.TIERS)) & {x[1] for x in targe["suffix"]}]
stun = next(f for f in suffixes if f.family == "StunThreshold")
picks = [AX.Target(f, AX.TIERS) for f in [stun] + [f for f in suffixes if f is not stun][:4]]
why = a.cant_happen(targe, picks, 1, ("Suffix", "StunThreshold"), (3, 3), 80, 50)
check("already" in why and "Stop at" in why and "2" in why, ("nothing to roll for at Stop at 1", why))
check(a.cant_happen(targe, picks, 2, ("Suffix", "StunThreshold"), (3, 3), 80, 50) == "", "one more of the others can roll")
check(AX.summarize(AX.simulate(targe, picks, 2, 80, ("Suffix", "StunThreshold"), trials=60, max_rolls=4000, seed=1, min_level=50)),
      "and has a cost")
why = a.cant_happen(targe, picks[:1], 1, ("Suffix", "StunThreshold"), (3, 3), 80, 50)
check("already" in why and "Stop at" not in why, ("nothing else is picked", why))
top = {x[1]: x[2] for x in targe["suffix"]}
low = max(top[i] for i in AX.target_ids(AX.Target(stun, ("T1",)))) - 1
why = a.cant_happen(targe, [AX.Target(stun, ("T1",))] + picks[1:], 1, ("Suffix", "StunThreshold"), (3, 3), low, 0)
check(why == "", ("at that item level the fractured one can't be the T1, but the others can roll", low, why))
SIM = lambda t, need: AX.summarize(AX.simulate(targe, t, need, 80, ("Suffix", "StunThreshold"), trials=500, max_rolls=9000, seed=4))
both, alone = SIM(picks[:2], 2), SIM(picks[1:2], 1)
check(abs(both["mean"] / alone["mean"] - 1) < 0.15, ("only the other one is left to roll", both["mean"], alone["mean"]))
# ---- the fractured one is a lower tier than the picked one: the run looks at the item and doesn't start
fams = {(f.affix, f.family): f for f in a.affixes.families("Amulets")}
life, cold = fams[("Prefix", "IncreasedLife")], fams[("Suffix", "ColdResistance")]
PENDANT = ("Item Class: Amulets\nRarity: Rare\nDoom Locket\nScarlet Pendant\n--------\nItem Level: 82\n--------\n"
           '{ Fractured Prefix Modifier "%s" (Tier: %d) — Life }\n+%s to maximum Life\n'
           '{ Prefix Modifier "Beryl" (Tier: 9) — Mana }\n+12(10-14) to maximum Mana\n'
           '{ Suffix Modifier "of the Student" (Tier: 7) — Attribute }\n+10(9-12) to Intelligence\n'
           '{ Suffix Modifier "of the Worm" (Tier: 5) — Life }\n2(1-2.1) Life Regeneration per second\n--------\nFractured Item\n')
LOW, TOP = PENDANT % ("Hale", 9, "15(10-19)"), PENDANT % ("Athlete's", 1, life.text("T1").split("+")[-1].split(" ")[0])
a._raws = {}
T = AX.Target
for targets, need, text_, refused in (([T(life, ("T1",)), T(cold, AX.TIERS)], 2, LOW, True), ([T(life, ("T1",))], 1, LOW, True),
                                      ([T(life, ("T1",)), T(cold, AX.TIERS)], 1, LOW, False)):
    got = a._cant_reach(None, targets, need, text_)
    check(bool(got) == refused, (need, "of", len(targets), "with a low fractured life", got))
    if got:
        check(got[0] == "BLOCKED" and "maximum Life" in got[2] and "T1" in got[2] and "Nothing was used" in got[2], got)
a._est_frac, a._est_weighted = T(life, ("T1",)), True
a._show_estimate({"mean": 83.0, "median": 60.0, "p90": 190.0, "hits": 600, "floor": 0})
check("if it is T1" in str(a.est_lbl.config.call_args_list[-1]), ("the page can't know its tier", a.est_lbl.config.call_args_list[-1]))
print(f"{ok} slot checks ok")
