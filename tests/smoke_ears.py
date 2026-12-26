# Safe edition: the live helper hears the player's own Ctrl+Alt+C (one clipboard read per press), says the result out loud,
# and checks the orb or omen the player is about to use. Run: python tests/smoke_ears.py
import os, time, queue as _queue
os.environ["POE2ROLLER_EDITION"] = "safe"
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
import poe2_affixes as AX, poe2_guide as G, poe2_voice as V
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1

# ---- stat names the way a person says them
for label, want in (("+# to maximum Life", "maximum Life"), ("+#% to Fire Resistance", "Fire Resistance"),
                    ("#% increased Movement Speed", "Movement Speed"), ("+# to Level of all Projectile Skills", "Level of all Projectile Skills"),
                    ("Adds # to # Fire Damage to Attacks", "added Fire Damage to Attacks"),
                    ("#% increased Evasion Rating / +# to maximum Life", "increased Evasion Rating and maximum Life"),
                    ("+# to Evasion Rating", "Evasion Rating"), ("+2 to Level of all Melee Skills", "Level of all Melee Skills"),
                    ("Gain #% of Damage as Extra Cold Damage", "Gain Damage as Extra Cold Damage"),
                    ("Minions have #% increased maximum Life", "Minions have increased maximum Life"),
                    ("#% reduced Attribute Requirements", "reduced Attribute Requirements"), ("", "")):
    check(V.plain_stat(label) == want, (label, V.plain_stat(label), want))

# ---- what is said about the item
Pm = AX.ModPool()
pool = G.Pool(Pm.data["Boots"]["Tasalian Greaves"], 82)
ms = G.make_want(pool, "prefix", "MovementVelocity", 1, "#% increased Movement Speed")
life = G.make_want(pool, "prefix", "IncreasedLife", 2, "+# to maximum Life")
fire = G.make_want(pool, "suffix", "FireResistance", 2, "+#% to Fire Resistance")
goal = G.Goal([(3, [ms, life, fire])])
TIERS = {}
def mod(side, fam, tier):                                    # tier 1 = the best this item level allows
    lad = sorted([x for x in pool.base[side] if x[0] == fam], key=lambda x: -x[2])
    TIERS[lad[tier - 1][1]] = tier
    return tuple(lad[tier - 1]) + (side,)
def item(*mods, rarity="rare"):
    return {"rarity": rarity, "mods": list(mods), "locked": set(), "corrupted": False, "tiers": dict(TIERS)}
def adv(step="exalt", *names):
    return {"step": step, "names": list(names)}
EX, REG = "Exalted Orb", "Regal Orb"
say = lambda old, new, ad, last=(), same=False: V.item_words(goal, old, new, ad, last, same)
L1, L3, F1, S1 = mod("prefix", "IncreasedLife", 1), mod("prefix", "IncreasedLife", 3), mod("suffix", "FireResistance", 1), mod("prefix", "MovementVelocity", 1)
junk = mod("suffix", "ColdResistance", 1)
check(say(None, item(rarity="normal"), adv("trans", "Orb of Transmutation")) == "Next: Orb of Transmutation.", say(None, item(rarity="normal"), adv("trans", "Orb of Transmutation")))
check(say(None, item(L1), adv("exalt", EX)) == "1 of 3. Next: Exalted Orb.", say(None, item(L1), adv("exalt", EX)))
check(say(item(L1), item(L1, junk), adv("exalt", EX), (EX,)) == "No.", "a miss with the same orb next: one word")
check(say(item(L1), item(L1, junk), adv("annul", "Orb of Annulment"), (EX,)) == "No. Next: Orb of Annulment.", "a miss, another orb next")
got = say(item(F1), item(F1, L1), adv("exalt", EX), (EX,))
check(got == "Got maximum Life, tier 1.", ("a wanted stat landed", got))
got = say(item(F1), item(F1, L1), adv("regal", REG), (EX,))
check(got == "Got maximum Life, tier 1. Next: Regal Orb.", got)
got = say(item(F1), item(F1, L3), adv("annul", "Orb of Annulment"), (EX,))
check(got == "Close, maximum Life, tier 3. Next: Orb of Annulment.", ("right stat, tier too low", got))
got = say(item(F1, L3), item(F1, L3, junk), adv("annul", "Orb of Annulment"), ("Orb of Annulment",))
check(got == "No.", ("a low tier from before isn't news", got))
got = say(item(F1, L1), item(L1), adv("exalt", EX), ("Orb of Annulment",))
check(got == "Lost Fire Resistance. Next: Exalted Orb.", ("a wanted stat went", got))
got = say(item(F1, L1), item(F1, L1, S1), adv("done"), (EX,))
check(got == "Stop, that's it.", got)
got = say(item(F1, L1), item(F1, L1), adv("exalt", EX), (EX,), True)
check(got == "No change. Next: Exalted Orb.", ("same item twice: the orb wasn't used", got))
got = say(item(F1), item(F1, junk), adv("restart"), (EX,))
check(got == "No. Put this one aside.", got)
check(say(item(F1), item(F1, junk), adv("stuck"), (EX,)) == "No. Put this one aside.", "stuck")
got = say(item(F1), item(F1, L1), adv("exalt_prefix", EX, G.OMEN["exalt_prefix"]), (EX,))
check(got == "Got maximum Life, tier 1. Next: Omen of Sinistral Exaltation, then Exalted Orb.", ("omen first", got))
# many bases side by side: the next copy is another item, not a changed one
C1, LR = mod("suffix", "ColdResistance", 2), mod("suffix", "LightningResistance", 1)
got = say(item(L1, F1), item(S1, junk), adv("exalt", EX), (EX,))
check(got == "1 of 3. Next: Exalted Orb.", ("two mods gone at once: another item", got))
got = say(item(L1, rarity="magic"), item(F1, rarity="magic"), adv("aug", "Orb of Augmentation"), ("Orb of Augmentation",))
check(got == "1 of 3. Next: Orb of Augmentation.", ("no orb swaps a magic item's mod: another item", got))
got = say(item(L1, F1), item(junk, rarity="magic"), adv("aug", "Orb of Augmentation"), (EX,))
check(got == "No. Next: Orb of Augmentation.", ("from rare to magic: another item, nothing good on it", got))
got = say(item(L1, junk), item(L1, C1), adv("exalt", EX), ("Chaos Orb",))
check(got == "No. Next: Exalted Orb.", ("a Chaos Orb swaps one mod: the same item", got))
got = say(item(junk, LR), item(L1, F1), adv("done"), ("Perfect Astrid's Creativity",))
check(got == "Stop, that's it.", got)
hidden = ("Unrevealed", G.UNREVEALED, 0, 0, (), "suffix")
got = say(item(F1), item(F1, hidden), adv("reveal"), (EX,))
check(got == "Next: reveal it at the Well of Souls.", ("an unrevealed mod isn't a miss", got))
got = say(item(F1), item(F1, hidden), adv("reveal", G.OMEN["echoes"]), (EX,))
check(got == "Next: reveal it at the Well of Souls, with Omen of Abyssal Echoes.", got)
got = say(item(F1), item(F1, L1), {"step": "lock", "names": [EX], "action": {"use": "Exalted", "lock": True}}, (EX,))
check(got == "Got maximum Life, tier 1. Next: Hinekora's Lock, then Exalted Orb.", ("the lock comes first", got))

# ---- the orb about to be used
OS, OD = G.OMEN["exalt_prefix"], G.OMEN["exalt_suffix"]
o = lambda name, ad: V.orb_words(name, ad)
check(o(EX, adv("exalt", EX)) == ("Right orb.", True), o(EX, adv("exalt", EX)))
check(o(EX, adv("exalt_prefix", EX, OS)) == ("Right orb. Is your omen on?", True), "the text can't tell whether an omen is on")
check(o(OS, adv("exalt_prefix", EX, OS)) == ("Right omen.", True), "right omen")
check(o(OD, adv("exalt_prefix", EX, OS)) == ("Stop. You need Omen of Sinistral Exaltation.", False), o(OD, adv("exalt_prefix", EX, OS)))
check(o("Chaos Orb", adv("exalt_prefix", EX, OS)) == ("Stop. You need Exalted Orb.", False), "wrong orb: the orb is named")
check(o("Greater Exalted Orb", adv("exalt", EX)) == ("Stop. You need Exalted Orb.", False), "another tier isn't the same orb")
check(o(EX, adv("exalt", "Perfect Exalted Orb")) == ("Stop. You need Perfect Exalted Orb.", False), "the other way round")
check(o(OD, adv("exalt", EX)) == ("Stop. No omen for this step.", False), "an omen where the step has none")
check(o(EX, adv("done")) == ("Stop. Your item is done.", False), "nothing more on a finished item")
check(o(EX, adv("restart")) == ("Stop. Put this item aside first.", False), "restart")
check(o(EX, None) == ("Copy your item first.", None), "no item read yet")
check(o(OD, {"step": "reveal", "names": [G.OMEN["echoes"]]}) == ("Stop. You need Omen of Abyssal Echoes.", False), "a step with only an omen")
check(o("Exalted Orb", {"step": "reveal", "names": []}) == ("Stop. No orb for this step.", False), "a step without a currency")
lk = {"step": "lock", "names": [EX], "action": {"use": "Exalted", "lock": True}}
check(o(G.LOCK, lk) == ("Right orb.", True) and o(EX, lk) == ("Right orb.", True), ("Hinekora's Lock is part of the step", o(G.LOCK, lk)))
check(o("Lesser Essence of the Body", {"step": "essence", "names": ["Greater Essence of the Body"]})[1] is False, "another essence")

# ---- the search text that lights the item up in the game's stash (checked with the app's own copy of the game's search)
import poe2_regex as RX
X = AX.ModExtra()
def head(side, mid, tier=1):
    n, t = X.names[mid][:2]
    return f'{{ {side.title()} Modifier "{n}" (Tier: {tier}) \u2014 Tag }}\n{t}\n'
def shown(base_, *mids, implicit=""):
    return (f"Item Class: Rings\nRarity: Rare\nSol Turn\n{base_}\n--------\nItem Level: 82\n--------\n{implicit}"
            + "".join(head(sd, i) for sd, i in mids))
rp = G.Pool(Pm.data["Rings"]["Ruby Ring"], 82)
rl, rf = G.make_want(rp, "prefix", "IncreasedLife", 2, "+# to maximum Life"), G.make_want(rp, "suffix", "FireResistance", 2, "+#% to Fire Resistance")
rc = G.make_want(rp, "suffix", "ColdResistance", 1, "+#% to Cold Resistance")
rg = G.Goal([(1, [rl]), (1, [rf, rc])])
def lad(side, fam, i): return (side, sorted([x for x in rp.base[side] if x[0] == fam], key=lambda x: -x[2])[i][1])
imp = '{ Implicit Modifier \u2014 Elemental, Fire, Resistance }\n+30(20-30)% to Fire Resistance\n--------\n'
miss = V.missing_wants(rg, [])
check(miss == [rl, rf, rc], miss)
text, left, also = V.light_text(X.names, rp, miss)
check(not left and not also and len(text) <= 250 and text.count('"') == 2, (text, left))
S_ = RX.Search(text)
check(not S_.matches(shown("Ruby Ring", implicit=imp)), "the base's own fire resistance doesn't light it up")
check(S_.matches(shown("Ruby Ring", lad("prefix", "IncreasedLife", 0), implicit=imp)) and S_.matches(shown("Ruby Ring", lad("prefix", "IncreasedLife", 1))), "both wanted tiers do")
check(not S_.matches(shown("Ruby Ring", lad("prefix", "IncreasedLife", 2))), "a lower tier doesn't")
check(S_.matches(shown("Ruby Ring", lad("suffix", "ColdResistance", 0))) and not S_.matches(shown("Ruby Ring", lad("suffix", "ColdResistance", 1))), "T1 only")
# what is on the item already isn't looked for any more, or it would be lit from the start
full = tuple(rp.by_id[lad("prefix", "IncreasedLife", 0)[1]][1]) + ("prefix",)
fr = tuple(rp.by_id[lad("suffix", "FireResistance", 0)[1]][1]) + ("suffix",)
check(V.missing_wants(rg, [full]) == [rf, rc], "life is there: only the resistances are looked for")
check(V.missing_wants(rg, [fr]) == [rl], "one of the two is enough: the other one isn't needed")
check(V.missing_wants(rg, [full, fr]) == [] and V.light_text(X.names, rp, []) == ("", [], []), "nothing left to look for")
# every stat of every item type, against every other mod its base can get
pairs = 0
for cls_ in Pm.data:
    b_ = next(iter(Pm.data[cls_])); q = G.Pool(Pm.data[cls_][b_], 100)
    for side in ("prefix", "suffix"):
        for fam_ in dict.fromkeys(x[0] for x in q.base[side]):
            w_ = G.make_want(q, side, fam_, 2, fam_)
            t_, l_, a_ = V.light_text(X.names, q, [w_])
            shared = {X.names[i][0].lower() for i in w_.ids if i in X.names} if a_ else set()      # said to the player
            if l_:
                continue
            se = RX.Search(t_)
            for sd in ("prefix", "suffix"):
                for x in q.base[sd]:
                    if x[1] in X.names:
                        pairs += 1
                        lit = bool(se.terms[0].find([head(sd, x[1]).split("\n")[0]]))
                        check(lit == (x[1] in w_.ids) or lit and X.names[x[1]][0].lower() in shared, ("lights up the right mods and no other", cls_, b_, fam_, x[1], t_, lit))
check(pairs > 50000, pairs)
# too long for the game's box: whole stats are left out and named, never half a text
many = [G.make_want(rp, sd, f_, 99, f_) for sd in ("prefix", "suffix") for f_ in dict.fromkeys(x[0] for x in rp.base[sd])]
text, left, also = V.light_text(X.names, rp, many)
check(len(text) <= 250 and left and RX.Search(text), (len(text), len(left)))
check(V.light_text({}, rp, [rl]) == ("", ["maximum Life"], []), "a mod without a name can't be looked for")
bp = G.Pool(next(iter(Pm.data["Belts"].values())), 82)
text, left, also = V.light_text(X.names, bp, [G.make_want(bp, "prefix", "IncreasedLife", 2, "+# to maximum Life")])
check("fecund" in text and not left and len(also) == 1 and "harge" in also[0], ("life on a belt shares a name with a flask mod: looked for, and said", text, left, also))

# ---- the voice: newest first, never raises, off means off
said = []
v = V.Voice(engine=lambda text, volume: said.append((text, volume)))
v.say("No.", 80); v.wait(); check(said == [("No.", 80)], said)
v.say("", 80); v.say("x", 0); v.wait(); check(len(said) == 1, "nothing to say, or volume 0")
v = V.Voice(engine=lambda text, volume: 1 / 0)
v.say("No.", 80); v.wait(); check("division" in v.problem, ("a broken voice says why and doesn't stop the program", v.problem))
v = V.Voice(engine=None)
check(v.say("No.", 80) is False, "no speech on this system")
check("<" not in V.for_windows("a < b & c").replace('<lang langid="409">', "").replace("</lang>", "") and "&lt;" in V.for_windows("a < b"), V.for_windows("a < b & c"))

check(V.speech_form("a < b", True) == ("a < b", 1 | 2 | 16), "English Windows: plain text")
check(V.speech_form("a < b", False) == (V.for_windows("a < b"), 1 | 2 | 8), "other Windows: asks for an English voice")

# ---- hearing Ctrl+Alt+C
m.KY.copy_taken, m.KY.settings_file = lambda: False, lambda: ""          # not what this PC really has: another program with Ctrl+Alt+C, the player's own keys
a = m.App()
a.clog.enabled = False
class D:
    def __init__(s, vk, flags=0): s.vkCode, s.flags = vk, flags
keys, front, count = {0x11, 0x12}, [True], [5]
m.VO.key_down = lambda vk: vk in keys
m.VO.game_in_front = lambda: front[0]
m.VO.clip_count = lambda: count[0]
reads = []
real_paste = m.pyperclip.paste
m.pyperclip.paste = lambda: (reads.append(1), real_paste())[1]
open_ = [True]
a._helper_open = lambda: open_[0]
ITEM = "Item Class: Boots\nRarity: Rare\nDoom Tread\nTasalian Greaves\n--------\nItem Level: 82\n--------\n"
def drain():
    out = []
    while True:
        try:
            out.append(a.q.get_nowait())
        except _queue.Empty:
            return out
DOWN, UP = 0x104, 0x105                                          # with Alt down Windows sends the "system" kind
def press(vk=0x43, flags=0, copies=True, text=ITEM, up=True):
    a._key_filter(DOWN, D(vk, flags))
    if copies:                                                   # the game copies after the key went down
        time.sleep(0.05); clip["t"] = text; count[0] += 1
    if up:
        a._key_filter(UP, D(vk, flags))
    t = time.time()
    while a.__dict__.get("_copy_busy") and time.time() - t < 3:
        time.sleep(0.01)
    return drain()
a._helper_look()                                                 # the window's own loop keeps this up to date
got = press()
check(got == [("copied", ITEM)] and len(reads) == 1, ("one press, one read", got, len(reads)))
reads.clear()
a._key_filter(DOWN, D(0x43)); a._key_filter(DOWN, D(0x43)); a._key_filter(DOWN, D(0x43))
time.sleep(0.05); count[0] += 1; a._key_filter(UP, D(0x43)); time.sleep(0.4)
check(len(drain()) == 1 and len(reads) == 1, ("a key held down is one press", reads))
reads.clear()
check(press(copies=False) == [] and reads == [], "nothing under the mouse: the clipboard isn't read at all")
for flag in (0x10, 0x02):
    check(press(flags=flag) == [] and reads == [], "a key press sent by another program doesn't count")
keys.discard(0x12); check(press() == [] and reads == [], "Ctrl+C alone isn't it")
m.KY.copy_taken = lambda: True; got = press(); check(got == [("copied", ITEM)] and len(reads) == 1, ("but it is when another program has Ctrl+Alt+C", got)); reads.clear()
m.KY.copy_taken = lambda: False; keys.add(0x12)
keys.discard(0x11); check(press() == [] and reads == [], "Alt+C alone isn't it"); keys.add(0x11)
check(press(vk=0x56) == [] and reads == [], "another key")
front[0] = False; check(press() == [] and reads == [], "only while the game is in front"); front[0] = True
open_[0] = False; a._helper_look(); check(press() == [] and reads == [], "only while the live helper is open")
open_[0] = True; a._helper_look()
check(actions == [], "nothing pressed, clicked or moved")

# ---- the helper takes it, and speaks
spoken = []
a.voice = type("Vo", (), {"say": lambda s, t, vol: spoken.append((t, vol)) or True, "problem": ""})()
pol = G.Policy(goal, pool, {}, G.load_essences(), "Boots")
R = G.simulate(pol, runs=20, seed=3, price=lambda n: 0.01)
a.g_routes = {"cls": "Boots", "base": "Tasalian Greaves", "ilvl": 82, "cheapest": R}
a.vars["g_class"].set("Boots")
class Lbl:
    def __init__(s): s.kw = {}
    def config(s, **k): s.kw.update(k)
del a._helper_open
h = m.GuideHelper(a, R)
h.status, h.verdict = Lbl(), Lbl(); h.winfo_exists = lambda: True
a.g_helper = h
a.check_text = lambda *x, **k: None
def cur(name, n=12):
    return f"Item Class: Stackable Currency\nRarity: Currency\n{name}\n--------\nStack Size: {n}/20\n--------\nRight click this item\n"
def copied(text):
    spoken.clear(); a.q.put(("copied", text)); a._poll(); return [t for t, _v in spoken]
check(copied(cur("Exalted Orb")) == ["Copy your item first."], ("orb before the item", spoken))
white = "Item Class: Boots\nRarity: Normal\nTasalian Greaves\n--------\nItem Level: 82\n"
got = copied(white)
check(len(got) == 1 and got[0].startswith("Next: Orb of Transmutation"), ("the item, then the first orb", got))
check(copied(cur("Orb of Transmutation")) == ["Right orb."], spoken)
check(h.verdict.kw == {"text": "Right orb.", "fg": m.GREEN} and "Orb of Transmutation (12" in h.status.kw["text"], ("shown too", h.verdict.kw, h.status.kw))
check(copied(cur("Chaos Orb")) == ["Stop. You need Orb of Transmutation."] and h.verdict.kw["fg"] == m.RED, (spoken, h.verdict.kw))
used = h.luck.uses
check(copied(white)[0].startswith("No change."), ("the orb wasn't used", spoken))
check(h.luck.uses == used, "nothing counted for it")
got = copied(ITEM.replace("Boots", "Gloves"))
check(got == ["That's not your item."], ("another item type", got))
check(copied("some text a player copied in chat") == [], "not an item: nothing said")
# the search text button: for the item of the last copy
put = []
a._clip_put = lambda t: put.append(t)
copied(white); h._light(); check(len(put) == 1 and "|" in put[0] and len(put[0]) <= 250, put)
check("maximum Life" in h.verdict.kw["text"] and "Movement Speed" in h.verdict.kw["text"], ("says what lights it up", h.verdict.kw))
a.vars["game_lang"].set("Deutsch"); h._light(); check(len(put) == 2 and put[1] != put[0] and len(put[1]) <= 250 and "maximum Life" in h.verdict.kw["text"], ("in German for a German game", put)); a.vars["game_lang"].set("English")
h._light(); check(put[2] == put[0], "and in English again"); del put[1:]
# F6 still works, and out of habit after the copy key it doesn't talk twice
rare = ITEM + '{ Prefix Modifier "Hellion\'s" (Tier: 1) — Speed }\n35% increased Movement Speed\n'
got = copied(rare)
check(len(got) == 1 and got[0].startswith("Got Movement Speed, tier 1"), got)
h._light(); check(len(put) == 2 and len(put[1]) < len(put[0]) and "Movement Speed" not in h.verdict.kw["text"], ("movement speed is on it now", put))
spoken.clear(); a.q.put(("check", rare)); a._poll()
check(spoken == [], ("F6 right after the copy: already said", spoken))
spoken.clear(); a.q.put(("check", white)); a._poll()
check(len(spoken) == 1, ("F6 with a new item talks as well", spoken))
# the switch and the volume
a.vars["voice_volume"].set(35); check(copied(rare) and spoken[0][1] == 35, spoken)
a.vars["voice_on"].set(False); check(copied(white) == [], "voice off"); a.vars["voice_on"].set(True)
# other languages: a name the app can't read is never called wrong
check(copied("Gegenstandsklasse: Stapelbar\nSeltenheit: Währung\nErhabene Sphäre\n--------\nStapelgröße: 3/20\n") == [], spoken)
m.IS_MAC = False
check("Ctrl+Alt+C" in m.GuideHelper.how_to() and "F6" not in m.GuideHelper.how_to(), ("one key is enough", m.GuideHelper.how_to()))
m.IS_MAC = True
check("F6" in m.GuideHelper.how_to() and "Read my item" in m.GuideHelper.how_to(), "Mac: not tried on a real one yet, so the other ways are named, too")
print(ok, "checks passed")
