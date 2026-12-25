"""Why damage and survivability go up or down with another item: which stats come, change and go, and what each of them brings on its own. The engine does the
counting (poe2_engine's questions "parts" and "without"), this module decides what to ask and makes the list the pages show. No GUI in here."""
import re

import poe2_engine as EN

NUMBER = r"[+-]?\d+(?:\.\d+)?"
SPAN = r"[+-]?\d+(?:\.\d+)? to [+-]?\d+(?:\.\d+)?"          # "Adds 3 to 6 Fire damage"
UNCOUNTED = ("charm slot", "grants skill")                   # what Path of Building takes over without a number for it
SMALL = 0.05                                                 # percent: what EN.percent calls "no change"
NOTHING = {"new": [], "changed": [], "gone": []}


def words(line):
    return " ".join(line.split())


def kind(line):
    """The same for two lines of one stat, whatever their numbers."""
    return re.sub(NUMBER, "#", words(line)).lower().replace("charm slots", "charm slot")


def _simple(line):
    """One amount in it, or one from-to: such lines can be added up."""
    n = len(re.findall(NUMBER, line))
    return n == 1 or n == 2 and bool(re.search(SPAN, line))


def summed(lines):
    """Several lines of one stat as one: "+12% ..." and "+16% to Chaos Resistance" are "+28% to Chaos Resistance"."""
    if len(lines) == 1 or len(set(lines)) == 1 and not re.search(NUMBER, lines[0]):
        return lines[0]
    if not all(_simple(l) for l in lines):
        return " and ".join(lines)
    first = re.findall(NUMBER, lines[0])
    total = iter([sum(x) for x in zip(*([float(t) for t in re.findall(NUMBER, l)] for l in lines))])
    signed = iter(t[0] in "+-" for t in first)
    return re.sub(NUMBER, lambda m: f"{next(total):{'+' if next(signed) else ''}g}", lines[0])


def between(old, new):
    """One stat before and after: "+26% → +40% to Cold Resistance"."""
    if _simple(old) and _simple(new):
        what = SPAN if re.search(SPAN, new) else NUMBER + "%?"
        a, b = re.search(what, old), re.search(what, new)
        if a and b:
            return f"{new[:b.start()]}{a.group(0)} → {new[b.start():]}"
    return f"{new} (before: {old})"


def enough(text, *numbers, goals=None):
    """Whether a line is about resistances that are full anyway, with each of these numbers (now, and with the new item): then more or less of it does nothing.
    goals: what the player wants to have at least, as in poe2_engine.warnings; he may want some to spare."""
    m = re.match(r"[+-]?\d[\d.%+→ -]*% to (.*)Resistances?$", text)
    kinds = [k for k in ("Fire", "Cold", "Lightning", "Chaos") if m and (k in m[1] or "all Elemental" in m[1] and k != "Chaos")]
    if not kinds or "Maximum" in m[1] or any((n.get(f"Missing{k}Resist") or 0) > 0 for n in numbers for k in kinds):
        return False
    want = lambda n, k: max(EN.highest(n, k), goals.get(k) or 0) + (0 if k == "Chaos" else goals.get("spare") or 0)
    return not goals or all(round(n.get(k + "ResistTotal") or 0) >= want(n, k) for n in numbers for k in kinds)


def _less(old, new):
    """Whether these lines of one stat bring less than those before, as far as that can be told."""
    amount = lambda lines: sum(float(t) for l in lines for t in re.findall(NUMBER, l))
    return not all(_simple(l) for l in old + new) or amount(new) < amount(old)


def plan(p):
    """parts' answer -> (rows, what to ask "without"). A row: {"group", "text", "keep": his own line, when a new item could be asked to have it, too, "ask": which answer, or None
    for one that can't be counted, "base": it's the base itself}."""
    stats, rows, each = {}, [], []
    for i, item in enumerate((p["old"], p["new"])):
        for l in (item or {}).get("lines") or []:
            stats.setdefault(kind(l["line"]), ([], []))[i].append(dict(l, line=words(l["line"])))

    where = lambda lines: [[l["kind"], l["at"]] for l in lines]

    def ask(new, drop, add=()):
        each.append({"new": new, "drop": where(drop), "add": where(add)})
        return len(each) - 1
    for old, new in stats.values():
        was, is_ = sorted(l["line"] for l in old), sorted(l["line"] for l in new)
        if was == is_:
            continue
        odd = any(l["extra"] or any(w in l["line"].lower() for w in UNCOUNTED) for l in old + new)
        row = {"group": "changed" if old and new else "new" if new else "gone", "keep": was[0] if len(old) == 1 and old[0]["kind"] == "explicitModLines" and _less(was, is_) else "", "ask": None,
               "text": between(summed(was), summed(is_)) if old and new else summed(was or is_)}
        if not odd:
            row["ask"] = ask(bool(new), new or old, old if new else ())
        rows.append(row)
    a, b, all_ = (p["old"] or {}).get("base"), p["new"]["base"], p["new"].get("lines") or []
    gone = " and ".join(x for x in (a, p.get("hand")) if x)                                 # a weapon for both hands: what was in the other one goes, too
    # the base itself, its armour, its damage, its quality: the new item's stats on the old one's base. Nothing there before: the new base alone
    rows.append({"group": "changed" if a else "new", "keep": "", "base": True,
                 "text": f"{b} instead of {gone}" if gone and gone != b else "Quality and base values" if a else b,
                 "ask": ask(False, p["old"].get("lines") or [], all_) if a else ask(True, all_)})
    return rows, each


def answer(ask, with_):
    """ask: the engine. with_: {"slot", "text": the new item, "dress": whether it gets his runes and quality first, "goals": his own goals}. None for an item the engine can't read or that can't
    be worn there. {"damage", "survivability": all of it in percent, "new", "changed", "gone": [[text, damage, survivability, his line, to keep it]] with what does the most
    first, "numbers": EN.rows, "now", "with"}. A percentage is what the stat brings on its own, against what he has today: of a new item what it is less without it, of his own what
    he loses with it. 0.0: it changes neither. Two times None: Path of Building can't count it."""
    p = ask("parts", with_)
    if not p.get("new"):
        return None
    rows, each = plan(p)
    got = ask("without", dict(with_, each=each))["each"] if each else []
    now, whole = p["now"], EN.verdict(p["now"], p["with"])
    at = lambda i: EN.verdict(now, got[i]) if i is not None and got[i] else (None, None)
    less = lambda x, y: [None if a is None or b is None else a - b for a, b in zip(x, y)]
    out = {"damage": whole[0], "survivability": whole[1], "new": [], "changed": [], "gone": [], "numbers": EN.rows(now, p["with"]), "now": now, "with": p["with"]}
    for row in rows:
        alone = row["group"] == "gone" or row.get("base") and row["group"] == "new"          # measured against today, not against the whole new item
        brings = list(at(row["ask"])) if alone else less(whole, at(row["ask"]))
        brings = [x if x is None or abs(x) >= SMALL else 0.0 for x in brings]
        if not row.get("base") or any(brings):                                               # a base that does the same isn't worth a line
            full = brings == [0.0, 0.0] and enough(row["text"], now, p["with"], goals=with_.get("goals"))
            out[row["group"]].append([row["text"] + " (you have enough)" * full, *brings, row["keep"]])
    return _sorted(out)


def _sorted(r):
    for group in ("new", "changed", "gone"):
        r[group] = sorted(r[group], key=lambda x: (x[1] is None and x[2] is None, -abs(x[1] or 0) - abs(x[2] or 0)))
    return r


def with_passives(r, text, new):
    """The answer for an item that a few attribute passives are switched for (poe2_upgrades.fix): what they bring stands there as a change of its own (text), the total and
    the numbers (new) are with them."""
    d, s = EN.verdict(r["now"], new)
    brings = [None if a is None or b is None else a - b if abs(a - b) >= SMALL else 0.0 for a, b in ((d, r["damage"]), (s, r["survivability"]))]
    return _sorted(dict(r, damage=d, survivability=s, changed=r["changed"] + [[text, *brings, ""]], numbers=EN.rows(r["now"], new), **{"with": new}))


def biggest(r, most=3):
    """[(text, percent, "damage" or "survivability")]: the few that do the most, for a small window."""
    rows = [("without " * (group == "gone") + x[0], *max(((x[1] or 0, "damage"), (x[2] or 0, "survivability")), key=lambda v: abs(v[0]))) for group in ("new", "changed", "gone") for x in r[group]]
    return sorted((x for x in rows if abs(x[1]) >= SMALL), key=lambda x: -abs(x[1]))[:most]
