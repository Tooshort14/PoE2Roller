---
name: patch-day
description: Update the app's game data after a Path of Exile 2 patch
disable-model-invocation: true
---

Bring `data/` up to the newest game version. Players spend currency on this data, so every change needs a reason
from the game before it is kept.

1. **Rebuild.** Run `python tools/rebuild_data.py`. It fetches the game files, runs every builder in order and lists
   the files that changed. If it says nothing changed, tell the owner and stop. If it says the source still has the files of
   an older version, wait: they came 48 minutes after the version number on 23 Dec 2026.
2. **Explain every change.** Compare each CHANGED file with `git show HEAD:data/<file>` entry by entry, using a
   script. Sort the changes into added, removed and altered, and count them. Done when every changed entry belongs
   to a named cause: a new item type, a changed level, a mod that moved, a renamed text.
3. **Confirm the surprises.** Anything removed, and any item type that gained or lost a whole kind of mod, must show
   in `game_data/data/mods.json` (`spawn_weights`) or in the patch notes. If it shows in neither, treat the builder
   as broken, not the game: restore that file with `git checkout -- data/<file>` and report it.
4. **Saved settings.** If an item type or mod family was renamed or removed, add it to `CLASS_RENAMES` or
   `FAMILY_RENAMES` in `poe2_affixes.py`, so players' saved targets still load.
5. **Rules.** Read the patch notes for crafting changes. Update `docs/crafting_mechanics.md` with the source and
   date. List changes the planner doesn't handle yet; don't build them now.
6. **Test.** Run `python tests/run_all.py`. A test that names old data gets the new value only when step 2 explains it.
7. **Report.** In plain words: the game version, what players will notice, how many new mods have no roll weight
   (they count as their type's median), and what was not checked in the game. Commit locally.

When the patch notes say a mod rolls more or less often, add it to `PATCHES` in `tools/patch_weights.py`.

Otherwise roll weights only change when Craft of Exile updates. Their file has to be saved by hand from craftofexile.com:
ask the owner, then run `python tools/rebuild_data.py --no-fetch --weights <file>`.
