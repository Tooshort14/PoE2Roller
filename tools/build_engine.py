"""Packs Path of Building's own calculation engine for PoE2 into data/pob_engine.zip, for the damage and survivability check (poe2_engine.py).
Path of Building is MIT licensed (github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2); its licence goes into the zip. Only the Lua files:
its pictures are 90% of the size, and the numbers don't need them.

    python tools/build_engine.py FOLDER OLD_FOLDER

FOLDER: a checkout of the newest release (git clone --depth 1 --branch v0.27.0 ...). OLD_FOLDER: a checkout of v0.26.0, the last one that kept
the campaign's rewards in the settings: codes saved by it or an older one need that list (poe2_engine.carry_over)."""
import json
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEFT_OUT = re.compile(r"^src/(Export|Assets)/|^src/(Update|LaunchServer|LaunchInstall)|QueryMods\.lua$|TradeSiteStats\.lua$")


def rewards(old):
    """[[setting's name, the reward's line or "" where the player picks one]]"""
    with open(os.path.join(old, "src", "Data", "QuestRewards.lua"), encoding="utf-8") as f:
        text, out = f.read(), []
    for m in re.finditer(r"\n\t\{(.*?)\n\t\},", text, re.S):
        get = lambda k: (re.search(r'\["%s"\] = "(.*?)",?\n' % k, m.group(1)) or [None, ""])[1]
        if '["useConfig"] = true' in m.group(1):
            out.append(["quest" + get("Description") + get("Area") + get("Info"), get("Stat")])
    return out


def main(new, old):
    files = {}
    for d, _dirs, names in os.walk(os.path.join(new, "src")):
        for n in names:
            rel = os.path.relpath(os.path.join(d, n), new).replace(os.sep, "/")
            if n.endswith(".lua") and not LEFT_OUT.search(rel) and ("/TreeData/" not in rel or n == "tree.lua"):
                files[rel[4:]] = os.path.join(d, n)
    libs = os.path.join(new, "runtime", "lua")
    for d, _dirs, names in os.walk(libs):
        for n in names:
            rel = os.path.relpath(os.path.join(d, n), libs).replace(os.sep, "/")
            if n.endswith(".lua") and n not in ("socket.lua", "lua-profiler.lua"):
                files[rel] = os.path.join(d, n)
    files["LICENSE.md"] = os.path.join(new, "LICENSE.md")
    with open(os.path.join(new, "manifest.xml"), encoding="utf-8") as f:
        version = re.search(r'<Version number="([\d.]+)"', f.read()).group(1)
    quests = rewards(old)
    if len(quests) < 10:
        sys.exit("The old version's campaign rewards weren't found.")
    path = os.path.join(ROOT, "data", "pob_engine.zip")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        put = lambda name, blob: z.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), blob, zipfile.ZIP_DEFLATED, 9)
        put("engine.json", json.dumps({"version": version, "quests": quests}, indent=0))
        for name in sorted(files):
            with open(files[name], "rb") as f:
                put(name, f.read())
    print(path, os.path.getsize(path), "bytes,", len(files), "files, Path of Building", version, "with", len(quests), "campaign rewards")


if __name__ == "__main__":
    main(*sys.argv[1:3])
