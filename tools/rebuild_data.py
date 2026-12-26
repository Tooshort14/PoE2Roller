"""Rebuilds the game data in data/ after a Path of Exile 2 patch, in the right order, and says what changed.

    python tools/rebuild_data.py                           fetch the newest game files, then rebuild
    python tools/rebuild_data.py --no-fetch                rebuild from the files already in game_data/
    python tools/rebuild_data.py --weights poec_data.json  also rebuild the roll weights (Craft of Exile's file)

The game files come from the RePoE PoE2 export on GitHub and go to game_data/ (not in git). If a step fails, data/
is put back as it was. The Craft of Exile file has to be saved by hand; without it the old weights stay, and mods
they don't know count as their type's median.
"""
import argparse
import csv
import io
import json
import os
import subprocess
import sys
import urllib.parse
import urllib.request

from build_lang_mods import FOLDERS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
GAME = os.path.join(ROOT, "game_data")
SOURCE = "https://raw.githubusercontent.com/repoe-fork/poe2/master/"
NEEDED = ("data/mods.json", "data/mods_by_base.json", "data/base_items.json", "data/uniques.json", "data/item_classes.json") + tuple(
    f"data/{folder}/{name}" for folder in FOLDERS.values() for name in ("mods.json", "item_classes.json", "base_items.json", "uniques.json"))
# later steps read what earlier ones write
STEPS = ("build_tiers.py", "build_mod_pool.py", "build_mod_extra.py", "build_bloodforged.py", "build_corruption.py",
         "build_essences.py", "build_rune_mods.py", "build_base_stats.py", "patch_weights.py", "build_lang_mods.py")


def fetch():
    """The files in game_data/. The source names a new game version (version.txt) up to an hour before it has made that
    version's files (exported-version.txt): until then this stops, or old numbers would be kept as the new patch's."""
    def get(name):
        print("fetching", name, flush=True)
        with urllib.request.urlopen(SOURCE + urllib.parse.quote(name), timeout=300) as r:
            return r.read()
    version = get("version.txt")
    live, made = version.decode().strip(), get("exported-version.txt").decode().strip()
    if live != made:
        sys.exit(f"The game is at {live}, but the source still has the files of {made}. Nothing was changed. Try again in an hour.")
    for name, blob in [("version.txt", version)] + [(n, get(n)) for n in NEEDED]:
        path = os.path.join(GAME, *name.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(blob)


def snapshot():
    out = {}
    for name in sorted(os.listdir(DATA)):
        with open(os.path.join(DATA, name), "rb") as f:
            out[name] = f.read()
    return out


def put_back(before):
    for name in set(os.listdir(DATA)) - set(before):
        os.remove(os.path.join(DATA, name))
    for name, blob in before.items():
        with open(os.path.join(DATA, name), "wb") as f:
            f.write(blob)


def rows(blob):
    return {tuple(r) for r in csv.reader(io.StringIO(blob.decode("utf-8")))}


def same(name, old, new):
    if old is None or new is None:
        return old is new
    if name.endswith(".json"):
        return json.loads(old) == json.loads(new)                    # the order of entries doesn't matter
    return old.replace(b"\r\n", b"\n") == new.replace(b"\r\n", b"\n")


def report(before, after):
    for name in sorted(set(before) | set(after)):
        old, new = before.get(name), after.get(name)
        if old == new:
            continue
        if same(name, old, new):
            with open(os.path.join(DATA, name), "wb") as f:          # keep the old bytes: no noise in git
                f.write(old)
            continue
        extra = ""
        if name.endswith(".csv") and old and new:
            extra = f": {len(rows(new) - rows(old))} rows added, {len(rows(old) - rows(new))} removed"
        print(f"CHANGED {name}{extra} ({len(old or b''):,} -> {len(new or b''):,} bytes)")
        yield name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--weights", help="Craft of Exile's poec_data.json")
    args = ap.parse_args()
    if not args.no_fetch:
        fetch()
    game = os.path.join(GAME, "data", "")
    with open(os.path.join(GAME, "version.txt"), encoding="utf-8") as f:
        print("Game version:", f.read().strip(), flush=True)
    before = snapshot()
    env = dict(os.environ, POE2_DATA=game, PYTHONUTF8="1")
    steps = [[s] for s in STEPS]
    if args.weights:
        steps.insert(3, ["build_coe_weights.py", os.path.abspath(args.weights), os.path.join(game, "mods.json")])
    for step in steps:
        print("running", step[0], flush=True)
        p = subprocess.run([sys.executable, os.path.join(ROOT, "tools", step[0])] + step[1:], cwd=ROOT, env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if p.returncode:
            put_back(before)
            print(p.stdout.decode("utf-8", "replace")[-3000:])
            sys.exit(f"{step[0]} failed. data/ is back as it was.")
        if step[0] == "patch_weights.py":
            print(p.stdout.decode("utf-8", "replace").strip())       # it may ask for a check by hand
    if not list(report(before, snapshot())):
        print("Nothing changed in data/.")
    if not args.weights:
        print("Roll weights were not rebuilt (no --weights file).")


if __name__ == "__main__":
    main()
