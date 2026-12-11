# PoE2 Roller

A new Path of Exile 2 crafting helper. It keeps the look of the PoE1 PoE Roller
(github.com/Tooshort14/PoERoller) but is being built from scratch, because PoE2 crafting is very different.

**Before doing anything else, read `claude/roller-handoff.md`, then `claude/ui-style.md`.**
The handoff explains how the PoE1 Roller worked, the lessons learned and the policy decisions.
The style guide is the look to keep: colours, fonts, buttons, layout and wording.

## Where this project stands

- `poe2_roller.py` (v0.8.0) has these tabs (Chaos spam, Transmute & Augment, Craft planner, Search regex,
  Waystone roller, Item check, Settings):
  - **Chaos spam**: right-clicks the Chaos Orb stack, left-clicks the item, copies it with Ctrl+Alt+C and repeats
    until 1-3 chosen stats (T1, or T1 or T2) are on the item, or a limit is hit. F9 start, F10 pause, F8 stop,
    mouse to a screen corner aborts. Stops on: match, max orbs, the item not changing (stall limit), wrong item
    type, non-rare item, no item text. Dry run moves the mouse without clicking. Fixed waits, no randomisation.
    "Regex: choose stats..." opens `StatPicker`: item types in a collapsible side menu (open by default), the
    T1/T2 list with odds per Chaos Orb, up to 3 chosen stats, and a ROLL COST panel (simulated average, median,
    90% Chaos Orbs; Divine and Exalted cost from poe.ninja prices or typed ones). The main tab shows the estimate.
    The Chaos picker has a Chaos Orb tier (Orb/Greater/Perfect = added mod level 0/35/50) for odds and price.
    The Chaos picker's Fractured box takes "unknown prefix/suffix" or the exact mod: it fills one slot of its
    kind, blocks its mod group, and a target it blocks is reported as impossible.
  - **Transmute & Augment**: normal bases -> one Transmutation, then one Augmentation only when it can still
    complete the target (magic = 1 prefix + 1 suffix; PoE2 has no Alteration, so a base is crafted once).
    Bases: one item, inventory (12x5), stash tab (12x12) or quad tab (24x24), with a cell grid to pick cells.
    Stash and quad modes have 4 Transmutation + 4 Augmentation stacks (blank = unused); when an orb does not
    apply, the next stack is tried on the same base, and the run stops only when all are empty
    (top-left/bottom-right cell centres picked once). Orb tiers Orb/Greater/Perfect = min mod level 0/55/70,
    a mod type's top tier never excluded. Stop on hit or keep going (hits marked green). Exact odds per base
    (`transaug_odds`), cost from poe.ninja orb prices. Empty cells are read once, quickly.
  - **Craft planner**: a route of steps (Transmutation, Augmentation, Regal, Exalted, Chaos, Annulment, Essence,
    Desecrate) with orb tier, omen (Sinistral/Dextral Exaltation, Greater Exaltation, Erasure, Annulment,
    Crystallisation, Necromancy) and repeat (once / until a stat lands / until done, max N). Monte Carlo
    (`poe2_tools.Planner`) on the Chaos spam tab's stats, base and item level: chance per try, uses per step,
    cost per try and per finished item from poe.ninja prices (Currency, Ritual = omens, Essences, Abyss) or
    typed essence/bone prices. Presets. Nothing is clicked.
  - **Search regex**: stash search text. Waystones/Tablets: the mod table with each type's bonuses
    (waystones, rarity, pack size, magic/rare, effectiveness), click to want -> avoid -> off, sort by a bonus,
    want any/all, minimum header totals (Item Rarity, Pack Size, Waystone Drop Chance). Gear: item type, click a
    stat for T1 or T2 / T1 only -> number-range regex on the shortest unique text. Character count vs a settable
    limit (default 250). Snippets are at least 4 letters, never across a number, and avoid common tooltip lines.
  - **Waystone roller**: goal = the Search regex tab's choices for Waystones or Tablets. One item / inventory /
    stash / quad (own cell grid, shared corner positions), Alchemy, Chaos and optional Exalted stacks (4 each in
    stash modes). Skips corrupted, magic, wrong item types; gives up on an item after N Chaos; total cap.
    Header label names ("Item Rarity: +X%" etc.) are inferred: confirm with a real Ctrl+Alt+C waystone copy.
  - **Item check**: F6 copies the hovered item (no click) and shows each mod's tier (T# of N on that base),
    prefix/suffix, fractured/desecrated, open slots; optional popup at the mouse. "Read clipboard" too.
  - **Settings**: always on top, click/copy waits, start countdown, dry run, risk notice.
- `poe2_tools.py`: no-GUI logic for the regex builder (`num_ge`, `unique_snippet`, `stat_regex`, `MapMods`),
  waystone reading and goals, and the craft planner. `data/PoE2_mod_extra.json` (`tools/build_mod_extra.py`):
  mod names, desecrated pools per base, waystone (130) and tablet (86) mods with bonuses; checked against the
  owner's poe2db list (105 of 106 identical).
- `poe2_affixes.py`: loads `data/PoE2_T1_T2_affixes.csv` and matches copied item text. With Advanced Mod
  Descriptions on, a mod matches by its affix name (e.g. "Merciless" = T1 % increased Physical Damage on bows);
  the few names shared by two families on one item type also need the mod text to match. Without the headers it
  falls back to the mod text and the value ranges. Not yet tested against real PoE2 copy text: check the
  header format (`{ Prefix Modifier "Name" (Tier: N) ... }`) the first time it runs live.
- All PoE1 features and game data were removed. Do not port or rebuild PoE1 crafting features
  (map rolling and the rest are useless in PoE2); design each PoE2 feature fresh from the PoE2 wiki or game. The PoE1 code was removed from this repo's
  history (2026-12-06); it is in the PoE1 repo if a generic piece is worth rebuilding (Pick/Find, clipboard item reader,
  regex matching, hotkeys, updater).
- Data folder `%APPDATA%\PoE2Roller` (exe) or next to the script; config `poe2_roller_config.json`;
  launcher data in `%LOCALAPPDATA%\PoE2Roller`; exe `PoE2Roller.exe`.
- `data/PoE2_T1_T2_affixes.csv`: T1 and T2 of every rollable PoE2 mod, from the game data (0.5.5.10).
- `data/PoE2_mod_pool.json`: per item type, every released base by name (1,774; [DNT] placeholders and
  unique-only bases left out) with a group (armour type, spell element, Runeforged, Golden, jewel type), drop
  level and its own mod pool (prefix/suffix with item level and mod groups). Built by `tools/build_mod_pool.py`
  from the RePoE PoE2 export. Some item types have bases with different pools (Wands/Staves by spell element,
  Crossbows vs Cannons, Waystones, Tablets, Relics), so the pool always comes from the chosen base. PoE2's game
  files only say whether a mod can roll (weight 1/0); real weights are hidden.
- Roll weights (v0.8.0, owner's decision 2026-12-06): `data/PoE2_mod_weights.json` holds Craft of Exile's PoE2
  community estimates, imported by `tools/build_coe_weights.py` from their public `poec_data.json` (matched to
  game mods by affix, mod groups, level and value ranges: 7,852 of 8,012 estimated tiers). `ModPool` applies
  them per base (mods they miss get their type's median). Claws, daggers, flails, one/two-hand axes and
  swords come from the Craft of Exile beta (beta.craftofexile.com, data 0.5.5.5, keyed by game mod id; packed
  file merged with COE_BETA_EXTRA=path). Tablets and waystones have no estimates: equal tiers + warnings.
  The weights file is git-ignored: it stays local and must NOT go into a release or GitHub until Craft of
  Exile's owner agrees (request pending). Releases without it fall back to equal tiers automatically.
- **1.0 (patch notes of 2026-12-08, launch 2026-12-11)**: the 0.5.5 data has a 1.0 overlay from
  `tools/patch_1_0.py` (run once, stamped in the pool JSON): gloves lost Critical Damage Bonus; quivers lost
  the Cremating/Entombing/Electrocuting tiers; jewels lost crit chance, typed crit damage, bleed/blind/daze/
  incision chance and weapon-type attack speed; desecrated Amanamu daze, Ulaman incision/bleed chance and the
  jewel bleed hybrid are gone, the wand bleed-magnitude one is now Damage over Time; staff/wand/focus spell
  gem levels are prefixes capped at +4/+5, +3/+4, +1 (tiers above the cap dropped); new T1 ranges for weapon
  crit (now increased local crit), Body Armour life, amulet spell damage, ring element/chaos damage, cast
  speed, quiver projectile speed and bow damage (T2 scaled from T1 = estimate); Sword Spear -> Bladed Spear.
  Second overlay `tools/patch_1_0_dec11.py` (notes update of 2026-12-11): wand/staff/focus Spell Damage and
  Spell Damage + Mana prefixes are "more Spell Damage" with the published tier values (focus loses Incanter's).
  Third overlay `tools/patch_1_0_suffixes.py`: the 13 wand/staff suffixes and 2 sceptre suffixes (names per
  GGG's page + poecaddy/mmoso: of Collecting, of Hoarding, of Putrification; wording from the game's existing
  lines; item levels unknown so set to 1; weights = median) and the Stout Crossbow removed.
  Checked 2026-12-11 10:00 PST: Craft of Exile (main and beta) still on data 0.5.5.5, poe2db not on 1.0 yet.
  Not covered (needs the 1.0 game data): new mods (18 weapon suffixes, belt flask prefix, gloves crit chance),
  "more" Fire/Cold/Lightning/Chaos/Physical caster prefixes (no values published), the 120+ new bases, the Traps class, new tier names,
  values the notes don't give. When a 1.0 export exists, rebuild the data and drop the overlay.
  Code: Tower Shields / Crest Shields / Targes read as Shields (`CLASS_ALIASES`); a tier name the data
  doesn't know counts by the game's `(Tier: N)` plus an exact match of the stat's lines (`target_hit`
  known/ambiguous); saved stats whose mod moved prefix<->suffix still load (`AffixData.family`); prices
  follow poe.ninja's current league unless the user picked one (`pick_league`, `league_manual`).
  Test: `tests/smoke_patch10.py`.
- Both stat pickers have a searchable Base dropdown (`BaseMenu`: search box, collapsible groups open by default)
  at the top; only stats whose mods are in that base's pool are listed, and chosen stats that can't roll there
  are dropped.
- Prices: poe.ninja `/poe2/api/economy/leagues` and `/exchange/current/overview?league=..&type=Currency`
  (primary currency is Divine; `primaryValue` per currency id). core.items names only chaos/divine/exalted;
  other lines are known by id (`perfect-chaos-orb`, `transmute`, `aug`...): see `ninja_name`. Fetched only on the button.
- Updater (`poe2_update.py`, v0.7.0+): on start (Settings: "Check for updates", on by default) and with
  "Check for updates now", it reads `api.github.com/repos/Tooshort14/PoE2Roller/releases/latest`. A newer tag
  shows a bar with Update / What's new / Later. Script version: downloads the release's `PoE2Roller-<ver>.zip`
  (checks `<zip>.sha256` if attached), backs up the files it replaces to `backup_v<old>/`, writes only app files
  (`poe2_*.py`, `data/*.json|csv`, launcher, readmes; never the config), and restarts through the launcher.
  Exe version: downloads `PoE2Roller.exe` and swaps it like PoE1. 404/no release = quiet.
  Release steps: bump APP_VERSION, commit, `python tools/make_release_zip.py`, create release tag `v<ver>` on
  GitHub and attach the zip and its .sha256 (only when the owner says to publish). The repo must be public.

## Standing rules

- After every change to the app: close the running PoE2 Roller, copy the changed files to the owner's PC
  (`Desktop\poestuff\PoE2Roller`), and start it again with `Start_PoE2Roller.bat`. Don't wait to be asked.

- GitHub: github.com/Tooshort14/PoE2Roller (public, created 2026-12-06; v0.7.0 released by the owner).
  Since 2026-12-06 15:59 the owner wants everything kept local: no push, release or other GitHub change
  until they say so again (commit locally only). The build workflow is
  manual-only for that reason.
- No input randomization or anything meant to evade detection. Keep the plain at-your-own-risk notice.
- Any feature that clicks in the game needs an emergency stop hotkey (PoE1 used F9/F10).
- New screens follow `claude/ui-style.md`: use `_tab`, `_card`, `tipped`, `InfoIcon`, the button styles.
- Smoke-test with stubbed tkinter before any live testing.

- Owner keeps Chrome open on the other monitor. Before any screenshot of the PC, check Chrome is in the granted apps (view-only) so it is not hidden; never click, type in or close it.
