"""
Market brain for Rolls of Exile: what is a copied item worth?

- Exchange items (currency, omens, essences, runes...): poe.ninja, instantly (poe2_prices.PriceBook).
- Uniques: the trade site, by name: the floor price of any copy, and the price of copies that roll at least
  as well as yours (how much your rolls are worth).
- Rares and magic items: a fair-value range from similar listings. All of the item's stats at 85% of their
  rolls first; when too few such items are listed, one stat at a time may be missing (a trade "count" group),
  so the answer always says how close the compared items are.

Every function takes the trade client and converter, so tests run without the network.
"""
import copy

import poe2_affixes as AX
import poe2_trade as TR

ENOUGH = 4            # sellers needed before an estimate is trusted (TradeClient.prices gives one price per seller)


def _chaos_values(prices, conv):
    return [conv(p) for p in prices]


def _stats_of(query):
    """All stat filters of a built query: the 'and' group's filters plus each count group as one."""
    groups = query["query"]["stats"]
    singles = list(groups[0]["filters"]) if groups else []
    others = groups[1:] if len(groups) > 1 else []
    return singles, others


def relaxed(query, need):
    """The query with its stats turned into one count group: any `need` of them must match."""
    q = copy.deepcopy(query)
    singles, others = _stats_of(q)
    filters = [dict(f) for f in singles]
    for g in others:                       # a stat the site has twice with the same words: an item has one of the two, so it counts once
        filters += [dict(f) for f in g.get("filters") or []]
    q["query"]["stats"] = [{"type": "count", "value": {"min": need}, "filters": filters}]
    return q


def estimate_rare(text, index, client, league, conv, pct=85):
    """Fair value of a rare/magic item. Returns {"need", "of", "total", "summary", "used", "skipped",
    "query", "confidence", "fixed"} or {"error": ...}. summary["n"] counts sellers. confidence: good / fair / rough,
    or few (under TR.MIN_SELLERS sellers: not a market price yet). fixed: the cheapest look price-fixed."""
    q, used, skipped = TR.build_query(text, index, pct)
    n = len(used)
    if not n:
        return {"error": "none of its stats are on the trade site", "skipped": skipped}
    tries = [(n, q)] + [(k, relaxed(q, k)) for k in range(n - 1, max(0, n - 3), -1) if k >= 1]
    best = None
    for k, qq in tries:
        total, prices = client.prices(qq, league)
        vals = _chaos_values(prices, conv)
        summ = TR.price_summary(vals)
        best = {"need": k, "of": n, "total": total, "summary": summ, "used": used, "skipped": skipped,
                "query": qq, "values": sorted(v for v in vals if v is not None), "fixed": TR.looks_price_fixed(prices)}
        if summ and summ["n"] >= ENOUGH:
            break
    miss = best["of"] - best["need"]
    many = best["summary"] and best["summary"]["n"] >= ENOUGH
    best["confidence"] = ("good" if not miss and many else "fair" if miss <= 1 and many else "rough")
    if best["summary"] and best["summary"]["n"] < TR.MIN_SELLERS:
        best["confidence"] = "few"
    return best


def unique_value(text, index, client, league, conv, pct=90, like=True):
    """A unique's price: floor (any copy) and like yours (its stats at pct% of your rolls). like=False: only the floor, for half the requests."""
    info = AX.parse_item(text)
    q, used, skipped = TR.build_query(text, index, pct)
    plain = copy.deepcopy(q)
    plain["query"]["stats"] = [{"type": "and", "filters": []}]
    t1, p1 = client.prices(plain, league)
    v1 = _chaos_values(p1, conv)
    floor = TR.price_summary(v1)
    out = {"name": info.get("name", ""), "floor": floor, "floor_total": t1, "like": None, "like_total": 0,
           "used": used, "query": q, "plain": plain, "values": sorted(v for v in v1 if v is not None),
           "fixed": TR.looks_price_fixed(p1)}
    if used and like:
        t2, p2 = client.prices(q, league)
        v2 = _chaos_values(p2, conv)
        out["like"], out["like_total"] = TR.price_summary(v2), t2
        if out["like"]:
            out["values"] = sorted(v for v in v2 if v is not None)
        out["fixed"] = out["fixed"] or TR.looks_price_fixed(p2)      # the headline comes from this page
    others = info.get("other") or []
    rq = [AX.roll_quality(b["lines"]) for b in others]
    rq = [r for r in rq if r is not None]
    out["roll"] = sum(rq) / len(rq) if rq else None
    return out


def price_any(text, index, client, league, conv, book=None):
    """Price whatever was copied. Returns a dict with "kind": exchange / unique / rare / none."""
    if book is not None:
        p = book.price_text(text)
        if p:
            nm, each, n, tot = p
            return {"kind": "exchange", "name": nm, "each_div": each, "stack": n, "total_div": tot}
    info = AX.parse_item(text)
    rar = (info.get("rarity") or "").lower()
    if rar == "unique":
        out = unique_value(text, index, client, league, conv)
        out["kind"] = "unique"
        return out
    if rar in ("rare", "magic"):
        out = estimate_rare(text, index, client, league, conv)
        out["kind"] = "rare"
        return out
    return {"kind": "none", "name": info.get("name") or "", "rarity": rar}


# ---- profit finder ----
def profit_rows(candidates, simulate, price_base, price_finished):
    """Rank crafts by profit. candidates: [{"label", ...}]; simulate(c) -> {"cost": chaos per finished item}
    or None; price_base(c) / price_finished(c) -> chaos or None. Returns rows sorted by profit, best first."""
    rows = []
    for c in candidates:
        try:
            sim = simulate(c)
            if not sim:
                continue
            base, sell = price_base(c), price_finished(c)
        except TR.RateLimited:
            raise
        except Exception as e:
            rows.append({"label": c.get("label", "?"), "error": str(e)})
            continue
        if sell is None or sim.get("cost") is None:
            continue
        cost = sim["cost"] + (base or 0) * sim.get("bases", 1)
        rows.append({"label": c.get("label", "?"), "cost": round(cost, 1), "sell": round(sell, 1),
                     "profit": round(sell - cost, 1), "margin": (sell - cost) / cost if cost else None,
                     "cand": c})
    rows.sort(key=lambda r: -(r.get("profit") if r.get("profit") is not None else -1e18))
    return rows
