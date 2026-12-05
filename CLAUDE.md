# PoE2 Roller

A new Path of Exile 2 crafting helper, started from the PoE1 PoE Roller (github.com/Tooshort14/PoERoller).

**Before doing anything else, read `claude/roller-handoff.md`.** It explains how the PoE1 Roller is built,
what is worth reusing, the lessons learned, the policy decisions, and the steps for a PoE2 version.

## Where this project stands

- Handoff step 1 is done: the code is a copy of the latest local PoE1 `chaos_map_ui.py` (with the Find
  feature), renamed to PoE2 Roller. Data folder `%APPDATA%\PoE2Roller` (exe) or next to the script;
  launcher data in `%LOCALAPPDATA%\PoE2Roller`; exe `PoE2Roller.exe`; `APP_VERSION = "0.1.0"`;
  `GITHUB_REPO = "Tooshort14/PoE2Roller"` (that repo does not exist yet, so the updater finds nothing).
- Everything else is still PoE1 logic. Start at handoff step 2: keep the generic parts, then replace the
  crafting data and loops with PoE2 rules, checking each against the PoE2 wiki or game.
- `WHATS_NEW` still lists PoE1 notes; rewrite it for the first PoE2 release.
- The craft-preset export still writes the marker key `mapchaosroller_craft`; change it once the PoE2
  preset format is settled (PoE1 presets will not apply to PoE2 anyway).

## Standing rules

- Do not push, publish or release anything to GitHub until the owner says so. The build workflow is
  manual-only for that reason.
- No input randomization or anything meant to evade detection. Keep the plain at-your-own-risk notice.
- Keep an emergency stop (F9/F10) working in every loop.
- Smoke-test with stubbed tkinter before any live testing.
