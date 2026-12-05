# PoE Roller: handoff notes (for continuing it, or starting a PoE2 version)

## What it is

Windows tkinter tool for Path of Exile 1. One file: `chaos_map_ui.py` (~12.6k lines). Repo: github.com/Tooshort14/PoERoller. Local branch `local-batch7`; live release v1.2.1 (APP_VERSION "1.2.1"). Latest local commits are NOT pushed (standing rule: do not post to GitHub until the owner says).

Tabs: Map chaos, Alteration crafting, Horticrafting, Essence crafting, Craft planner, Settings. Plus Regex builder, item regex editor, odds windows, Best base, Fracture cost, What's new.

## Architecture worth reusing

* Config in `DEFAULTS` plus a JSON file in `DATA_DIR`; Settings tab edits it.
* Screen positions: each action has an X/Y pair, set with a "Pick" button (physical screen coords).
* Craft loops read the item via Ctrl+C / Ctrl+Alt+C and match user regexes against the text.
* `craft_data()` builds mod tables; `_strip_markup` removes `[Key|Shown]` markup from mod text.
* Tests: `/tmp/smoke.py` with stubbed tkinter (smoke th5 th11 tc7 tf4 tf5 tfs tp tstat tsim). These were scratch files, not in the repo; recreate if needed.

## "Find" feature (auto-locate orbs instead of Pick)

* `learn_icon(xk,x,y,half)` saves a crop under `<DATA_DIR>/icons/<key>.png` at every Pick.
* `find_icons(xk, area, stash_type)` screenshots the PoE window region (inventory = right side, stash = left side) and template-matches with pure Pillow (`match_template`: downscale, per-window brightness normalisation, stddev guard, colour guard, coarse then fine search).
* Stash draws orbs smaller than inventory, so the stash search tries several template scales (0.87, 0.78, 0.95, 0.70, 1.0, 1.10) and stops at the first that hits.
* `add_find_menu` adds a "Find" menu (In inventory / In stash) next to every Pick. Settings has the stash tab type (Currency / Quad / Normal).
* During a search the window goes fully transparent (`-alpha 0`) so it never ends up behind the game.
* Verified live on one PC: inventory found all 3 annul stacks; stash found the Annulment swirl.
* Limits: item art and craft buttons change, so Find only works for fixed art such as currency. A new orb needs one Pick first. Bundled icon art was rejected (GGG's copyright; no downloads possible from the build workspace).

## Lessons learned

* Hover highlights change pixels, so matching must be brightness-tolerant.
* Colour guard needed, otherwise gold orbs match blue ones.
* Speed: downscale templates (ds = round(width/12)) and restrict the search region.
* The game is borderless fullscreen and steals focus; the first click after a focus change only focuses.
* Automated clicking by the tool landed on the game at times; always keep an emergency stop (F9/F10 hotkeys exist).

## Policy note

GGG's rules restrict automation of repeated actions. A decision was made NOT to add input randomization to evade detection. The app should carry a plain at-your-own-risk notice. Same consideration applies to any PoE2 version.

## Starting a PoE2 version

1. Copy the repo, rename the app and data folder, reset APP_VERSION.
2. Keep the generic parts: UI shell, config, Pick/Find, regex builder, clipboard item reader, test stubs.
3. Replace the crafting data and loops: PoE2 currencies, mod pools and crafting rules differ; re-check each against the PoE2 wiki/game before porting (do not assume PoE1 logic).
4. Re-check the PoE2 window class name (`_game_rect` looks for "POEWindowClass") and the item-copy text format; both may differ.
5. Re-learn icons in-game; PoE2 art is 3D-rendered and sizes differ.
6. Test with the smoke-test approach before any live testing.
