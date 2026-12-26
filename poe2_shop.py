"""Your Merchant's Tab (Ange) listings, read from the trade site: what's been undercut, what isn't selling, what's
gone (probably sold), and a suggested new price. Only reads the trade site; nothing in the game is touched here."""
import datetime
import json
import os
import re
import urllib.parse

import poe2_trade as TR

ENOUGH = 3                    # different sellers needed before a market price counts (TR.MIN_SELLERS)
COMPARE = "securable"         # compare with instant-buyout listings (what buyers can actually buy right away)


# ---------------------------------------------------------------------------------------------------------------
# trade site
# ---------------------------------------------------------------------------------------------------------------
def my_query(account):
    """Every listing of one account (Name#1234), offline merchant listings included, newest first."""
    return {"query": {"status": {"option": "any"},
                      "filters": {"trade_filters": {"filters": {"account": {"input": account.strip()}}}}},
            "sort": {"indexed": "desc"}}


def listings(client, query, league, n=100):
    """(total, raw fetch results) for a trade query: one search, then fetches of 10 ids each."""
    lg = urllib.parse.quote(league)
    res = client._req(f"{TR.TRADE_API}/search/poe2/{lg}", query)
    ids = (res.get("result") or [])[:n]
    out = []
    for i in range(0, len(ids), 10):
        got = client._req(f"{TR.TRADE_API}/fetch/{','.join(ids[i:i + 10])}?query={res.get('id', '')}&realm=poe2")
        out += [r for r in (got.get("result") or []) if r]
    return res.get("total", len(ids)), out


def clean(desc):
    """'+16 to [Intelligence|Intelligence]' -> '+16 to Intelligence'; '[Physical] Damage' -> 'Physical Damage'."""
    return re.sub(r"\[([^\]|]*)\|?([^\]]*)\]", lambda m: m.group(2) or m.group(1), desc or "").strip()


def _mod_text(m):
    return clean(m.get("description") if isinstance(m, dict) else m)


RARITY = {0: "Normal", 1: "Magic", 2: "Rare", 3: "Unique"}


def row_of(r):
    """A fetched listing as a flat row."""
    it, ls = r.get("item") or {}, r.get("listing") or {}
    price, st = ls.get("price") or {}, ls.get("stash") or {}
    rar = it.get("rarity") or RARITY.get(it.get("frameType"), "")
    name = it.get("name") or ""
    base = it.get("baseType") or it.get("typeLine") or ""
    title = f"{name}, {base}" if name else (it.get("typeLine") or base)
    if it.get("stackSize") and it.get("stackSize") > 1:
        title = f"{it['stackSize']}x {title}"
    return {"id": r.get("id") or it.get("id"), "title": title, "name": name, "base": base, "rarity": rar,
            "ilvl": it.get("ilvl"), "amount": price.get("amount"), "currency": price.get("currency") or "",
            "indexed": ls.get("indexed") or "", "tab": st.get("name") or "", "x": st.get("x"), "y": st.get("y"),
            "w": it.get("w") or 1, "h": it.get("h") or 1, "stack": it.get("stackSize"),
            "mods": [_mod_text(m) for m in (it.get("explicitMods") or [])], "item": it}


def hours_listed(indexed, now=None):
    try:
        t = datetime.datetime.strptime(indexed, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except (TypeError, ValueError):
        return None
    now = now or datetime.datetime.now(datetime.timezone.utc)
    return max(0.0, (now - t).total_seconds() / 3600)


def _stat_filters(item, pct):
    """One 'and' filter per explicit (and fractured/desecrated) mod: the item's own stat id, min = pct% of it."""
    out = []
    for key in ("fracturedMods", "explicitMods", "desecratedMods"):
        for m in item.get(key) or []:
            if not isinstance(m, dict) or not m.get("hash"):
                continue
            sid = m["hash"][5:] if m["hash"].startswith("stat.") else m["hash"]
            f = {"id": sid, "disabled": False}
            v = TR.line_value(_mod_text(m))
            if v is not None and v > 0:
                f["value"] = {"min": int(v * pct / 100) if v >= 1 else round(v * pct / 100, 2)}
            out.append(f)
    return out


def compare_queries(row, pct=85):
    """[(label, query)] to find listings like this one, best match first. [] = not compared (currency etc.)."""
    it, rar = row["item"], (row["rarity"] or "").lower()
    base = {"status": {"option": COMPARE}}
    if rar == "unique" and row["name"]:
        plain = dict(base, name=row["name"], type=row["base"], stats=[{"type": "and", "filters": []}])
        stats = _stat_filters(it, pct)
        out = []
        if stats:
            out.append(("rolled like yours", {"query": dict(plain, stats=[{"type": "and", "filters": stats}]),
                                              "sort": {"price": "asc"}}))
        out.append(("any copy", {"query": plain, "sort": {"price": "asc"}}))
        return out
    if rar in ("rare", "magic"):
        stats = _stat_filters(it, pct)
        if not stats:
            return []
        q = dict(base, stats=[{"type": "and", "filters": stats}])
        if row["base"]:
            q["type"] = row["base"]                # the trade site gives magic items' base too
        out = [("all its stats", {"query": q, "sort": {"price": "asc"}})]
        for k in range(len(stats) - 1, max(0, len(stats) - 3), -1):
            if k >= 1:
                qq = dict(q, stats=[{"type": "count", "value": {"min": k}, "filters": stats}])
                out.append((f"{k} of its {len(stats)} stats", {"query": qq, "sort": {"price": "asc"}}))
        return out
    return []


def market(client, row, league, conv, account="", pct=85, odd=None):
    """Cheapest similar items from other sellers: {"label", "total", "min", "low", "n", "fixed"} in Chaos, or None (odd, a list, then has the
    prices nobody can read: others sell one, in a currency without a rate).
    n counts sellers: one price each (their cheapest copy), so one seller with ten copies is one price. fixed: the
    cheapest look price-fixed (TR.looks_price_fixed). Tries the closest match first and widens until there are
    ENOUGH sellers."""
    me = (account or "").strip().lower()
    best = None
    for label, q in compare_queries(row, pct):
        total, got = listings(client, TR.one_per_seller(q), league, n=10)
        vals, raw, seen = [], [], set()
        for r in got:
            ls = r.get("listing") or {}
            who = ((ls.get("account") or {}).get("name") or "").lower()
            if (me and who == me) or (who and who in seen):
                continue
            seen.add(who)
            raw.append(ls.get("price") or {})
            v = conv(ls.get("price") or {})
            if v is not None:
                vals.append(v)
            elif odd is not None:
                odd.append(ls.get("price"))
        summ = TR.price_summary(vals)
        if summ:
            best = {"label": label, "total": total, "min": summ["min"], "low": summ["low"], "n": summ["n"],
                    "fixed": TR.looks_price_fixed(raw)}
            if summ["n"] >= ENOUGH:
                break
    return best


# ---------------------------------------------------------------------------------------------------------------
# what to do with each listing
# ---------------------------------------------------------------------------------------------------------------
def nice_amount(a):
    a = float(a)
    return str(int(a)) if a == int(a) else f"{a:g}"


CHEAPER = {"divine": ("chaos", "exalted"), "chaos": ("exalted",)}


def suggest(row, my_chaos, mk, hours, stale_hours=12, drop_pct=10, under_pct=5, tolerance=3, units=None):
    """(status, reason, new amount or None, its currency). status: ok / undercut / slow / unknown.
    The new price is a whole number, never below half the current one. When that can't be done in the listing's
    currency (1 Divine), it moves to a cheaper one (Chaos, then Exalted) using units = {currency: Chaos each}.
    Listings worth 1 Chaos or less aren't watched."""
    amt, cur = row.get("amount"), row.get("currency") or ""
    if amt is None or not my_chaos:
        return "unknown", "no price on it", None, cur
    amt = float(amt)
    if my_chaos <= 1:
        return "ok", "1 Chaos or less: not watched", None, cur
    target, note = None, ""
    if mk and mk.get("n"):
        ref = mk["min"] if (row["rarity"] or "").lower() == "unique" else mk["low"]
        if ref < my_chaos * (1 - tolerance / 100):
            n = mk["n"]
            if n < ENOUGH:              # one seller isn't a market price: no price drop on that
                note = f"similar ones from {fmt_c(ref)}, but only {n} seller{'' if n == 1 else 's'}: not a market price"
            elif mk.get("fixed"):
                note = f"similar ones from {fmt_c(ref)}, but the cheapest look price-fixed: check the trade site"
            else:
                target = ref * (1 - under_pct / 100)
                status, reason = "undercut", f"similar ones from {fmt_c(ref)}"
    if target is None and hours is not None and hours >= stale_hours:
        target = my_chaos * (1 - drop_pct / 100)
        status, reason = "slow", f"listed {int(hours)} h, not sold"
    if target is None:
        return "ok", note, None, cur
    target = max(target, my_chaos * 0.5)
    # whole numbers, rounded down; another currency only when the listing's own can't get within 10%
    each_own = my_chaos / amt
    options = [(int(amt * target / my_chaos), cur, each_own)]
    for c2 in CHEAPER.get(cur, ()):
        each = (units or {}).get(c2)
        if each:
            options.append((int(target / each), c2, each))
    n0 = options[0][0]
    if n0 >= 1 and n0 * each_own < my_chaos * 0.999 and n0 * each_own >= target * 0.9:
        return status, reason, n0, cur              # close enough in the listing's own currency: keep it
    best = None
    for n, c2, each in options:
        if n >= 1 and n * each < my_chaos * 0.999 and (best is None or n * each > best[0] * best[2] * 1.001):
            best = (n, c2, each)
    if best:
        return status, reason, best[0], best[1]
    return status, reason + " (can't go lower)", None, cur


def fmt_c(chaos):
    return f"{chaos:,.0f}c" if chaos >= 10 else f"{chaos:.1f}c" if chaos >= 1 else f"{chaos:.2g}c"          # 1 Exalted Orb: 0.03c, not 0


# ---------------------------------------------------------------------------------------------------------------
# memory between checks (what was listed last time, what we already pinged about)
# ---------------------------------------------------------------------------------------------------------------
class ShopState:
    def __init__(self, folder):
        self.path = os.path.join(folder, "shop.json") if folder else None
        self.seen, self.markets, self.pinged, self.account, self.league, self.empty = {}, {}, {}, "", "", 0
        if self.path and os.path.exists(self.path):
            try:
                d = json.load(open(self.path, encoding="utf-8"))
                self.seen, self.markets, self.pinged = d.get("seen", {}), d.get("markets", {}), d.get("pinged", {})
                # numbers saved before 0.17 counted listings, not sellers (no "fixed" key): check those again
                self.markets = {k: v for k, v in self.markets.items()
                                if not isinstance(v, dict) or v.get("mk") is None or "fixed" in v["mk"]}
                self.account, self.league = d.get("account", ""), d.get("league", "")
            except (OSError, ValueError):
                pass

    def save(self):
        if not self.path:
            return
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump({"account": self.account, "league": self.league, "seen": self.seen, "markets": self.markets,
                           "pinged": self.pinged}, f)
        except OSError:
            pass

    def update(self, rows, account="", league=""):
        """Remember this check's listings; returns the ones listed last time that are gone now. A new account or another league
        starts fresh, and one empty answer in a row is not trusted (a glitch would look like everything sold)."""
        acct = (account or "").strip().lower()
        if acct != self.account or league and self.league and league != self.league:
            self.account, self.seen, self.markets, self.pinged, self.empty = acct, {}, {}, {}, 0
        self.league = league or self.league
        if not rows and self.seen and self.empty < 1:
            self.empty += 1
            return []
        self.empty = 0
        now = {r["id"]: {"title": r["title"], "amount": r["amount"], "currency": r["currency"]} for r in rows}
        gone = [dict(v, id=k) for k, v in self.seen.items() if k not in now]
        self.seen = now
        for k in list(self.markets):
            if k not in now:
                self.markets.pop(k, None)
        for k in list(self.pinged):
            if k not in now:
                self.pinged.pop(k, None)
        return gone

    def due(self, rows, n, now_ts, every_s):
        """Up to n listings whose market price is oldest (never checked first)."""
        def age(r):
            m = self.markets.get(r["id"])
            return -1e18 if not m else m.get("ts", 0)
        cands = [r for r in rows if compare_queries(r) and now_ts - (self.markets.get(r["id"]) or {}).get("ts", 0)
                 >= every_s]
        return sorted(cands, key=age)[:n]

    def ping_once(self, lid, status):
        """True the first time a listing gets this status (so each problem pings once)."""
        if self.pinged.get(lid) == status:
            return False
        self.pinged[lid] = status
        return True
