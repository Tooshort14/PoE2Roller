"""
Appraise (no GUI): is an item you found worth crafting on?

1. hint(): instant and offline. The built-in lists (WANTED, below) name the stats players pay for on each item type;
   an item with two top-tier (T1-T2) stats from its list and room to add more is "worth a look".
2. The market (on the player's click only): the dearest rares of the same base that have the item's wanted stats.
   extra_counts() counts which other listed stats most of them carry; finishes() turns the commonest ones that still
   fit into targets (keep your stats, add those at T2 or better).
3. verdict(): Worth crafting (it sells for more than even an unlucky craft costs, 9 in 10 cost less), A gamble (more
   than the average cost only), Not worth it, or Unknown (too few sellers, or a cost or price we don't know).

The lists are the owner's rules of thumb plus exceptions (2026-12-20): defences that match the base, life,
resistances; boots need movement speed; caster weapons want spell levels and spell damage; attack weapons want
physical damage, added damage, attack speed and crit. UPDATE THEM EVERY LEAGUE (claude/project-notes.md: "Rebuild").
Every number is an estimate.
"""
import re
from collections import Counter

from poe2_affixes import template

WANTED_REV = "1.0 Conquerors of Wraeclast (2026-12-20)"
TOP = 2                       # "top tier" = T1 or T2
MIN_LISTINGS = 5              # fewer dearest rares than this: the market can't say what sells
MIN_SHARE = 0.25              # an extra stat must be on at least a quarter of them
MIN_SELLERS = 3               # same rule as the Build crafter: fewer sellers isn't a market price

_DEF = (r"(Armour|Evasion Rating|Energy Shield|Armour and Evasion|Armour and Energy Shield|Evasion and Energy Shield|"
        r"Armour, Evasion and Energy Shield)")
LIFE = ("life", r"to maximum Life( /|$)")
RES = ("resistance", r"^\+#% to (Fire|Cold|Lightning|Chaos) Resistance$|to all Elemental Resistances$")
ARMOUR_PIECE = [("% defences", r"^#% increased " + _DEF + r"( /|$)"),
                ("flat defences", r"^\+# to (Armour|Evasion Rating|maximum Energy Shield)( /|$)"), LIFE, RES]
ATTACK = [("% physical damage", r"increased Physical Damage"),
          ("added damage", r"^Adds # to # (Physical|Fire|Cold|Lightning) Damage$"),
          ("attack speed", r"increased Attack Speed$"),
          ("crit", r"(increased Critical Hit Chance|to Critical Damage Bonus)$"),
          ("skill levels", r"to Level of all (Melee|Projectile) Skills"),
          ("elemental damage with attacks", r"increased Elemental Damage with Attacks")]
SPELL_LEVELS = ("spell skill levels", r"to Level of all (\w+ )?Spell Skills")
CAST = ("cast speed", r"increased Cast Speed$")
WANTED = {
    "Body Armours": ARMOUR_PIECE, "Helmets": ARMOUR_PIECE,
    "Gloves": ARMOUR_PIECE + [("attack speed", r"increased Attack Speed$"),
                              ("melee skill levels", r"to Level of all Melee Skills"),
                              ("added damage to attacks", r"^Adds # to # \w+ damage to Attacks$")],
    "Boots": ARMOUR_PIECE + [("movement speed", r"increased Movement Speed")],
    "Rings": [LIFE, RES, CAST, ("added damage to attacks", r"^Adds # to # \w+ damage to Attacks$"),
              ("rarity", r"increased Rarity of Items found"), ("all attributes", r"to all Attributes$")],
    "Amulets": [("skill levels", r"to Level of all \w+ Skills"), ("spirit", r"to Spirit$"),
                ("% maximum life", r"increased maximum Life$"), LIFE, RES,
                ("energy shield", r"(increased maximum Energy Shield|to maximum Energy Shield)$"),
                ("crit", r"(Critical Hit Chance|Critical Damage Bonus)$"), ("spell damage", r"increased Spell Damage$"),
                CAST],
    "Belts": [LIFE, RES, ("armour", r"^\+# to Armour$")],
    "Wands": [SPELL_LEVELS, ("spell damage", r"more Spell Damage"), ("extra damage", r"of Damage as Extra \w+ Damage"),
              CAST, ("spell crit", r"(Critical Hit Chance for Spells|Critical Spell Damage Bonus)$")],
    "Foci": [SPELL_LEVELS, ("% energy shield", r"^#% increased Energy Shield( /|$)"), CAST,
             ("spell crit", r"(Critical Hit Chance for Spells|Critical Spell Damage Bonus)$"), RES],
    "Sceptres": [("spirit", r"increased Spirit"), ("minion skill levels", r"to Level of all Minion Skills"),
                 ("allies' damage", r"^Allies in your Presence deal"), ("minion life", r"^Minions have .*maximum Life")],
    "Quivers": [("projectile skill levels", r"to Level of all Projectile Skills"),
                ("bow damage", r"Damage with Bow Skills"), ("attack speed", r"increased Attack Speed$"),
                ("attack crit", r"(Critical Hit Chance|Critical Damage Bonus) for Attack"),
                ("added damage to attacks", r"to Attacks$")],
}
WANTED["Staves"] = WANTED["Wands"]
for _c in ("Bows", "Crossbows", "Spears", "One Hand Maces", "Two Hand Maces", "Quarterstaves", "Claws", "Daggers",
           "Flails", "One Hand Axes", "Two Hand Axes", "One Hand Swords", "Two Hand Swords", "Talismans"):
    WANTED[_c] = ATTACK
REQUIRED = {"Boots": "movement speed"}        # without it (or room for it) the item isn't worth a look
NOUN = {"Body Armours": "body armours", "Foci": "foci", "Staves": "staves"}


def plain(text):
    """Mod text with every number and range as '#': '+(140-159) to maximum Life' -> '+# to maximum Life'."""
    t = re.sub(r"-?\d+(?:\.\d+)?\(-?[\d.]+--?[\d.]+\)", "#", text or "")       # advanced copy: 168(160-179)
    t = re.sub(r"\(-?[\d.]+--?[\d.]+\)", "#", t)
    return re.sub(r"(?<![\w#])-?\d+(?:\.\d+)?", "#", t).strip()


def wanted_label(cls, text):
    """The list's name for a stat ('life', 'resistance'...) when it's on this item type's list, else None."""
    t = plain(text)
    for label, rx in WANTED.get(cls, ()):
        if re.search(rx, t):
            return label
    return None


def noun(cls):
    return NOUN.get(cls, (cls or "items").lower())


def rare_room(info):
    """{"prefix": n, "suffix": n}: how many more mods an analyzed item can take as a rare."""
    slots = dict(zip(("prefix", "suffix"), info.get("slots") or (3, 3)))
    for m in info.get("mods", []):
        slots[(m.get("kind") or "Suffix").lower()] -= 1
    return {k: max(0, n) for k, n in slots.items()}


def hint(info, side_of=None):
    """The instant line for an item (poe2_affixes.analyze_item output). side_of(label) -> "prefix"/"suffix"/None:
    where a required stat would go, so 'room for movement speed' can be judged. Returns {"level": "look"/"maybe"/
    "no"/"", "wanted": [(label, line, tier)], "text"}. Offline: the built-in lists only, no prices."""
    cls = info.get("item_class") or ""
    if cls not in WANTED:
        return {"level": "", "wanted": [], "text": f"No built-in list for {noun(cls)} yet: Appraise still asks the "
                                                    "market."}
    rarity = (info.get("rarity") or "").lower()
    if rarity == "unique":
        return {"level": "no", "wanted": [], "text": "A unique: its stats can't be crafted."}
    if info.get("corrupted"):
        return {"level": "no", "wanted": [], "text": "Corrupted: it can't be crafted any more."}
    if info.get("unidentified"):
        return {"level": "no", "wanted": [], "text": "Unidentified: identify it first to see its stats."}
    got = []
    for m in info.get("mods", []):
        if "desecrated" in (m.get("flags") or "").lower() and m.get("tier") is None:
            continue
        line = (m.get("lines") or [m.get("name") or ""])[0]
        label = wanted_label(cls, " / ".join(m.get("lines") or [line]))
        if label and m.get("tier") and m["tier"] <= TOP:
            got.append((label, line, m["tier"]))
    op = info.get("open") or {}
    if rarity == "rare":
        room = op.get("prefix", 0) + op.get("suffix", 0)
        room_side = {"prefix": op.get("prefix", 0), "suffix": op.get("suffix", 0)}
    else:                                       # white or magic: it can still become a rare
        room_side = rare_room(info)
        room = sum(room_side.values())
    need = REQUIRED.get(cls)
    if need and not any(lb == need for lb, _l, _t in got):
        has_any = any(wanted_label(cls, " / ".join(m.get("lines") or [])) == need for m in info.get("mods", []))
        side = side_of(need) if side_of else None
        if not has_any and not (side and room_side.get(side, 0) > 0):
            return {"level": "no", "wanted": got, "text": f"{noun(cls).capitalize()} need {need}, and there's no room "
                                                          "to add it."}
    labels = ", ".join(dict.fromkeys(lb for lb, _l, _t in got))
    more = f"room for {room} more" if room > 0 else "no room for more"
    if len(got) >= 2 and room > 0:
        return {"level": "look", "wanted": got, "text": f"Worth a look: {len(got)} top-tier stats players want on "
                                                        f"{noun(cls)} ({labels}), {more}."}
    if len(got) == 1 and room > 0:
        return {"level": "maybe", "wanted": got, "text": f"Maybe: 1 top-tier stat players want on {noun(cls)} "
                                                         f"({labels}), {more}."}
    if got:
        return {"level": "full", "wanted": got, "text": f"Good stats ({labels}) but no room to add more: price it as "
                                                        "it is."}
    return {"level": "no", "wanted": [], "text": f"Probably not worth crafting on: no top-tier stat from the list for "
                                                 f"{noun(cls)}."}


def family_of_text(text, fams, name=None, names=None):
    """The Fam (poe2_pobcraft) a listed mod line belongs to, or None. With the affix name the site sends ("Fecund")
    and the game's names ({mod id: [affix name, text]}), a hybrid line goes to the hybrid stat, not the plain one."""
    t = template(text)
    hits = [f for f in fams if t in f.temps]
    if name and names and len(hits) > 1:
        named = [f for f in hits if any((names.get(mid) or [""])[0] == name for mid, _l, _w, _p in f.tiers)]
        if named:
            return named[0]
    return hits[0] if hits else None


def extra_counts(listings, fams, cls, keep, names=None):
    """[(Fam, count)] most common first: stats from the list that the dearest listings carry, besides the ones the
    item already has (`keep`: set of (side, family)). listings: [[mod line, or (line, affix name)]]. Each listing
    counts a stat once."""
    c = Counter()
    for mods in listings:
        seen = set()
        for entry in mods:
            line, name = entry if isinstance(entry, tuple) else (entry, None)
            f = family_of_text(line, fams, name, names)
            if f is None or (f.side, f.family) in keep or (f.side, f.family) in seen or wanted_label(cls, line) is None:
                continue
            seen.add((f.side, f.family))
            c[(f.side, f.family)] += 1
    by = {(f.side, f.family): f for f in fams}
    return [(by[k], n) for k, n in c.most_common()]


def finishes(counts, n_listings, room, groups_taken=()):
    """Up to two targets: [[Fam to add]], best first. The commonest extras on at least MIN_SHARE of the listings
    that fit the open slots (room: {"prefix": n, "suffix": n}) and don't share a mod group with what's kept."""
    ok = [f for f, n in counts if n >= max(1, MIN_SHARE * n_listings)]
    taken = set(groups_taken)
    pick, left = [], dict(room)
    for f in ok:
        if left.get(f.side, 0) <= 0 or (f.groups & taken):
            continue
        pick.append(f)
        left[f.side] -= 1
        taken |= f.groups
        if len(pick) == 2:
            break
    out = []
    if pick:
        out.append(pick)
    if len(pick) == 2:
        out.append(pick[:1])
    return out


def verdict(cost, bad, sell, sellers, unknown=(), own=False, listed=False):
    """("worth"/"gamble"/"no"/"unknown", reason). cost and bad: one finished item's average and unlucky (9 in 10 cost
    less) cost, in Divine Orbs; bad None = too swingy to bound. sell: what the finished item sells for (average of the
    cheapest sellers); sellers: how many. unknown: what has no price. own: the costs include what your item sells for now (instead of crafting
    you could sell it). listed: finished ones are for sale, also when none has a price that can be read. Never guesses: a missing number is unknown."""
    if sell is None or sellers < MIN_SELLERS:
        return "unknown", (f"only {sellers} seller{'s' if sellers != 1 else ''} of a finished one: not a market price"
                           if sell is not None else "the finished ones for sale have no price that can be read" if listed else "nobody sells a finished one")
    if cost is None or cost == float("inf"):
        return "unknown", "no way to finish it was found"
    if unknown:
        if sell <= cost:
            return "no", f"it sells for less than the priced part of the craft ({', '.join(unknown)} has no price)"
        return "unknown", f"{', '.join(unknown)} has no price"
    if bad is not None and sell > bad:
        return "worth", f"it sells for more than {'your item plus even an unlucky craft' if own else 'even an unlucky craft costs'}"
    if sell > cost and own:
        return "gamble", "it sells for more than your item plus an average craft, but " + (
            "not an unlucky one" if bad is not None else "some crafts cost far more")
    if sell > cost:
        return "gamble", ("it sells for more than the average cost, but an unlucky craft costs more" if bad is not None
                          else "it sells for more than the average cost, but some crafts cost far more")
    return "no", "you'd get more by selling it as it is" if own else "an average craft costs more than it sells for"


def finish_order(f):
    """Sort key, the one to show first: worth it before a gamble before unknown before not worth it (when one way doesn't pay, the unknown one still can),
    then by what is left over."""
    return ("worth", "gamble", "unknown", "no").index(f["verdict"][0]), (f.get("cost") or 0) - (f.get("sell") or 0)


VERDICT_TEXT = {"worth": "Worth crafting", "gamble": "A gamble", "no": "Not worth it", "unknown": "Unknown"}
