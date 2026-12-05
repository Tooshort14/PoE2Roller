# PoE2 Roller

A new Path of Exile 2 crafting helper. It keeps the look of the PoE1 PoE Roller
(github.com/Tooshort14/PoERoller) but is being built from scratch, because PoE2 crafting is very different.

**Before doing anything else, read `claude/roller-handoff.md`, then `claude/ui-style.md`.**
The handoff explains how the PoE1 Roller worked, the lessons learned and the policy decisions.
The style guide is the look to keep: colours, fonts, buttons, layout and wording.

## Where this project stands

- `poe2_roller.py` (v0.2.0) has two tabs:
  - **Chaos spam**: right-clicks the Chaos Orb stack, left-clicks the item, copies it with Ctrl+Alt+C and repeats
    until 1-3 chosen stats (T1, or T1 or T2) are on the item, or a limit is hit. F9 start, F10 pause, F8 stop,
    mouse to a screen corner aborts. Stops on: match, max orbs, the item not changing (stall limit), wrong item
    type, non-rare item, no item text. Dry run moves the mouse without clicking. Fixed waits, no randomisation.
    "Regex: choose stats..." opens `StatPicker`, the T1/T2 list for an item type.
  - **Settings**: always on top, click/copy waits, start countdown, dry run, risk notice.
- `poe2_affixes.py`: loads `data/PoE2_T1_T2_affixes.csv` and matches copied item text. With Advanced Mod
  Descriptions on, a mod matches by its affix name (e.g. "Merciless" = T1 % increased Physical Damage on bows);
  the few names shared by two families on one item type also need the mod text to match. Without the headers it
  falls back to the mod text and the value ranges. Not yet tested against real PoE2 copy text: check the
  header format (`{ Prefix Modifier "Name" (Tier: N) ... }`) the first time it runs live.
- All PoE1 features and game data were removed. Do not port or rebuild PoE1 crafting features
  (map rolling and the rest are useless in PoE2); design each PoE2 feature fresh from the PoE2 wiki or game. The PoE1 code is still in this repo's
  first commit and in the PoE1 repo if a generic piece is worth rebuilding (Pick/Find, clipboard item reader,
  regex matching, hotkeys, updater).
- Data folder `%APPDATA%\PoE2Roller` (exe) or next to the script; config `poe2_roller_config.json`;
  launcher data in `%LOCALAPPDATA%\PoE2Roller`; exe `PoE2Roller.exe`; `APP_VERSION = "0.1.0"`.
- `data/PoE2_T1_T2_affixes.csv`: T1 and T2 of every rollable PoE2 mod, from the game data (0.5.5.10).
- No updater yet. When one is added, its repo is `Tooshort14/PoE2Roller` (does not exist yet).

## Standing rules

- Do not push, publish or release anything to GitHub until the owner says so. The build workflow is
  manual-only for that reason.
- No input randomization or anything meant to evade detection. Keep the plain at-your-own-risk notice.
- Any feature that clicks in the game needs an emergency stop hotkey (PoE1 used F9/F10).
- New screens follow `claude/ui-style.md`: use `_tab`, `_card`, `tipped`, `InfoIcon`, the button styles.
- Smoke-test with stubbed tkinter before any live testing.
