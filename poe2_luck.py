"""Craft luck card for Rolls of Exile: how lucky a finished craft was compared with the estimate, as a short card the
player can paste on Discord.

Two ways to know "how lucky":
- One currency with a fixed chance per use (Chaos spam): the chance p comes from the app's estimate (1 / average
  uses), and the share of crafters who need more than n uses is (1 - p) ** n.
- A planner route: the share of the route's simulated crafts that cost more than yours (runs that gave up count
  as costing more).

Both rest on the app's roll weights, which are community estimates (the game hides the real ones), so every figure
is labelled an estimate. Nothing here touches the game.
"""

APP_LINE = "Rolls of Exile · github.com/Tooshort14/RollsOfExile"


def geometric_share(p, n):
    """Share of crafters who need more than n uses at a chance p per use, or None without an estimate."""
    if not p or p <= 0 or p >= 1 or not n or n < 1:
        return None
    return (1 - p) ** n


def sample_share(costs, failed, mine):
    """Share of simulated crafts that cost more than `mine` (failed runs count as more), or None."""
    total = len(costs) + max(0, failed)
    if not total or mine is None:
        return None
    return (sum(1 for c in costs if c > mine) + max(0, failed)) / total


def share_text(share):
    """0.82 -> "luckier than 82% of crafts like it"; under a half it reads as unlucky."""
    if share is None:
        return ""
    if share >= 0.5:
        return f"luckier than {round(share * 100)}% of crafts like it"
    return f"unluckier than {round((1 - share) * 100)}% of crafts like it"


def card(title, headline, sub, share):
    """The card's content: what was crafted, the result line, the estimate line, and the luck share (or None)."""
    return {"title": title, "headline": headline, "sub": sub, "share": share, "luck": share_text(share)}


def discord_text(c):
    """The card as a few lines to paste on Discord."""
    lines = [f"**{c['headline']}**" + (f"  ·  {c['title']}" if c.get("title") else "")]
    if c.get("luck"):
        lines.append(f"{c['luck'][0].upper()}{c['luck'][1:]} (estimate)")
    if c.get("sub"):
        lines.append(c["sub"])
    lines.append(f"-# {APP_LINE}")
    return "\n".join(lines)
