"""Craft luck card for Rolls of Exile: how lucky a finished craft was compared with the estimate, as a short card the
player can paste on Discord.

Two ways to know "how lucky":
- Chaos spam: the share of the simulated runs behind the page's cost that needed more orbs than yours. When some of those
  were cut off, a fixed chance per orb fills in: p = 1 / average, and (1 - p) ** n crafters need more than n orbs.
- A planner route: the share of the route's simulated crafts that cost more than yours (runs that gave up count
  as costing more).
A share here is two numbers: of those who needed more than you, and of those who needed fewer. Whoever needed exactly as
many is neither: nobody is luckier than a hit with the first orb.

Both rest on the app's roll weights, which are community estimates (the game hides the real ones), so every figure
is labelled an estimate. Nothing here touches the game.
"""

APP_LINE = "Rolls of Exile · github.com/Tooshort14/RollsOfExile"


def geometric_share(p, n):
    """(share of crafters who need more than n uses at a chance p per use, share who need fewer), or None without an estimate."""
    if not p or p <= 0 or p >= 1 or not n or n < 1:
        return None
    return (1 - p) ** n, 1 - (1 - p) ** (n - 1)


def run_share(res, used):
    """(share of crafters who need more than `used` orbs, share who need fewer), from a cost estimate (poe2_affixes.summarize), or None."""
    if not res or not res.get("mean") or not used:
        return None
    runs, cut = res.get("runs") or [], res.get("cut") or []
    if res.get("capped") and not res.get("own"):
        return geometric_share(1 / res["mean"], used)
    seen = len(runs) + sum(1 for n in cut if n >= used)
    return ((sum(1 for n in runs if n > used) + seen - len(runs)) / seen, sum(1 for n in runs if n < used) / seen) if seen else None


def sample_share(costs, failed, mine):
    """(share of simulated crafts that cost more than `mine`, share that cost less), or None. Failed runs count as more."""
    total = len(costs) + max(0, failed)
    if not total or mine is None:
        return None
    return (sum(1 for c in costs if c > mine) + max(0, failed)) / total, sum(1 for c in costs if c < mine) / total


def share_text(share):
    """(0.82, 0.1) -> "luckier than 82% of crafts like it". Unlucky when more needed fewer than needed more. "" when it nearly always works
    at the first try: no luck in that."""
    if share is None or max(share) < 0.005:
        return ""
    more, fewer = share
    return f"{'luckier' if more >= fewer else 'unluckier'} than {min(99, round(max(share) * 100))}% of crafts like it"


def card(title, headline, sub, share):
    """The card's content: what was crafted, the result line, the estimate line, and the luck share (or None)."""
    luck = share_text(share)
    return {"title": title, "headline": headline, "sub": sub, "share": share, "luck": luck, "good": luck.startswith("luckier")}


def discord_text(c):
    """The card as a few lines to paste on Discord."""
    lines = [f"**{c['headline']}**" + (f"  ·  {c['title']}" if c.get("title") else "")]
    if c.get("luck"):
        lines.append(f"{c['luck'][0].upper()}{c['luck'][1:]} (estimate)")
    if c.get("sub"):
        lines.append(c["sub"])
    lines.append(f"-# {APP_LINE}")
    return "\n".join(lines)
