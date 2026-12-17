"""
Rules for the automation tools (Stash tools page and the Craft queue): which items to move, salvage, sell or
identify, and craft-queue jobs. Only decisions live here; the clicking is in poe2_roller (with dry run, the stop
key and the screen-corner abort like every other run).

Automating the game goes against Grinding Gear Games' rules: these tools are the user's own risk.
"""
import json
import re

import poe2_affixes as AX

RARITIES = ("Normal", "Magic", "Rare", "Unique", "Other")


def rarity_of(text):
    r = (AX.parse_item(text).get("rarity") or "").title()
    return r if r in RARITIES[:4] else ("Other" if r else "")


def unidentified(text):
    return any(l.strip() == "Unidentified" for l in (text or "").splitlines())


def t1_count(text, analyze):
    """Tier-1 mods on the item, using the app's analyzer (analyze(text) -> poe2_affixes.analyze_item result)."""
    try:
        return sum(1 for m in analyze(text).get("mods", []) if m.get("tier") == 1)
    except Exception:
        return 0


def matches(text, rule, analyze=None):
    """rule: {"rarities": [..], "cls": "Rings", "text": "life", "keepers": bool, "min_t1": 1}."""
    if not text or "Rarity:" not in text:
        return False
    info = AX.parse_item(text)
    rar = rarity_of(text)
    if rule.get("rarities") and rar not in rule["rarities"]:
        return False
    cls = (rule.get("cls") or "").strip().lower()
    if cls and cls not in (info.get("item_class") or "").lower():
        return False
    pat = (rule.get("text") or "").strip()
    if pat:
        try:
            if not re.search(pat, text, re.I):
                return False
        except re.error:
            if pat.lower() not in text.lower():
                return False
    if rule.get("keepers") and analyze is not None:
        if rar not in ("Magic", "Rare") or t1_count(text, analyze) < int(rule.get("min_t1", 1) or 1):
            return False
    return True


def junk(text, analyze, min_t1=1, rarities=("Normal", "Magic", "Rare")):
    """To sell or salvage: of the chosen rarities, never uniques or currency, fewer than min_t1 tier-1 mods,
    and not something you are crafting on (fractured items are kept)."""
    if not text or "Rarity:" not in text:
        return False
    rar = rarity_of(text)
    if rar not in rarities or rar in ("Unique", "Other"):
        return False
    if "Fractured Item" in text:
        return False
    return t1_count(text, analyze) < max(1, int(min_t1))


# ---- craft queue jobs ----
JOB_KEYS = ("name", "cls", "base", "ilvl", "targets", "need", "steps", "cells", "max_total", "stop_hit")


def make_job(name, cls, base, ilvl, targets_json, need, steps, cells, max_total, stop_hit):
    return {"name": name, "cls": cls, "base": base, "ilvl": int(ilvl), "targets": list(targets_json),
            "need": int(need), "steps": [dict(s) for s in steps], "cells": sorted([list(c) for c in cells]),
            "max_total": int(max_total), "stop_hit": bool(stop_hit)}


def load_jobs(raw):
    try:
        jobs = json.loads(raw or "[]")
    except Exception:
        return []
    return [j for j in jobs if isinstance(j, dict) and all(k in j for k in JOB_KEYS)]


def job_label(job):
    n = len(job.get("targets", []))
    return f"{job.get('base') or job.get('cls')}: {job.get('need', 1)} of {n} stat(s)"
