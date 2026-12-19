# PoE2 crafting mechanics (game version 1.0, Conquerors of Wraeclast)

The rules the craft guide is built on. Each line says where it was checked. "Game text" means the item's own
description in the 1.0 client data (RePoE export in data/, or poe2db, which reads the client).
Checked 18 Dec 2026.

## Item rules
- Normal → Magic → Rare. An item never goes down in rarity, and nothing wipes it back to white:
  PoE2 has no Orb of Scouring and no Orb of Alteration (Craft of Exile notes; poe-vault). A failed magic base is
  thrown away (or annulled down and augmented again).
- Magic: at most 1 prefix + 1 suffix. Rare: at most 3 prefixes + 3 suffixes (game text on Augmentation/Exalted).
- Item level gates tiers: a mod tier can roll only if its level is at or below the item level.
- Two mods of the same mod group can't be on one item (RePoE "groups"; the simulator already enforces this).
- Weights: the game's weights are hidden in 1.0 data. The app uses Craft of Exile's tables where it has them and
  a typical weight otherwise (see poe2_affixes.ModPool).

## Minimum modifier level (Greater and Perfect orbs)
Game text, poe2db item headers:

| Orb | Greater | Perfect |
|---|---|---|
| Transmutation | 44 | 70 |
| Augmentation | 44 | 70 |
| Regal | 35 | 50 |
| Exalted | 35 | 50 |
| Chaos | 35 | 50 |

A mod type whose best tier for this item level is below the floor still rolls at that best tier (poe2db
"Minimum Modifier Level" note; GGG forum answers). The simulator's `eligible()` does exactly this.
(The app used 55/70 for all of them until this was checked; fixed.)

## Basic currency (game text)
- Transmutation: Normal → Magic with 1 mod.
- Augmentation: Magic, adds 1 mod (only into the open side).
- Regal: Magic → Rare, keeps mods, adds 1.
- Alchemy: Normal or Magic → Rare with 4 random mods (old mods are not kept).
- Exalted: Rare, adds 1 mod (max 6).
- Chaos: Rare, removes 1 random mod and adds 1 random mod.
- Annulment: Magic or Rare, removes 1 random mod.
- Divine: rerolls the numbers inside each mod's range. Blessed: implicits only.
- Fracturing Orb: rare with at least 4 *fracturable* mods; a random one becomes fractured (can't be removed or
  changed). Not on an item that already has a fractured mod. Desecrated mods can't be fractured (1.0 notes).
- Vaal Orb: corrupts; outcomes include no change, rerolled mods, an enchantment, a socket (poe2wiki). Nothing
  but corruption currency works afterwards.
- Hinekora's Lock: the item foresees the result of the next currency used on it; hovering a currency shows the
  result without using it. Any change to the item ends the foresight. So one Lock can preview several different
  currencies, and you use the one whose preview you like (or a harmless one to move on).

## Omens (game text: "your next ... will ...")
| Currency | Omen | Effect |
|---|---|---|
| Exalted | Sinistral / Dextral Exaltation | adds only a prefix / only a suffix |
| Exalted | Greater Exaltation | adds two mods (both get the orb's minimum level) |
| Exalted | Homogenising Exaltation | adds a mod sharing a tag with a mod already on the item |
| Exalted | Catalysing Exaltation | uses up all Catalyst quality to raise the chance of that mod type |
| Regal | Sinistral / Dextral Coronation | adds only a prefix / suffix |
| Regal | Homogenising Coronation | same-tag mod |
| Alchemy | Sinistral / Dextral Alchemy | maximum number of prefixes / suffixes |
| Chaos | Sinistral / Dextral Erasure | removes only a prefix / suffix |
| Chaos | Whittling | removes the lowest-level mod |
| Annulment | Sinistral / Dextral Annulment | removes only a prefix / suffix |
| Annulment | Greater Annulment | removes two mods |
| Annulment | Light | removes only desecrated mods |
| Perfect/Corrupted Essence, Alloy | Sinistral / Dextral Crystallisation | removes only a prefix / suffix |
| Desecration | Sinistral / Dextral Necromancy | adds only a prefix / suffix |
| Desecration (reveal) | Abyssal Echoes | reroll the three offered mods once |
| Desecration (weapon/jewellery) | Sovereign / Liege / Blackblooded | guarantees an Ulaman / Amanamu / Kurgal mod |
| Desecration | Putrefaction | replaces every mod with up to 6 unrevealed ones and corrupts |
| Divine | the Blessed / Sanctification | implicits only / sanctify a rare (no more crafting after) |
| Vaal | Corruption | always a change (no longer obtainable since 0.5, poe2wiki) |

Which omens can be got: sources disagree (Coronation, Alchemy and Greater Annulment omens stopped dropping in
0.3 per game8; some 1.0 lists show them from Ritual again; Homogenising was Standard-only in 0.5). The
four Chaotic waystone omens are gone in 1.0 (GGG notes). **Rule used by the guide: an omen is offered only when it
has a live market price**, with a setting to allow all.

## Essences (poe2db per-class tables, data/PoE2_essences.json)
- Lesser / normal / Greater: Magic → Rare, adding a guaranteed mod: a fixed tier of a normal mod for that item
  class (e.g. Lesser ≈ T9, normal ≈ T6, Greater ≈ T4 of added fire damage on martial weapons; mobalytics).
- Perfect (and the specials Hysteria, Delirium, Horror, Insanity, Abyss, Breach): on a Rare, remove a random
  mod and add the guaranteed mod (often an essence-only mod). If the essence's side is full, the removed mod
  comes from that side. It can't be used when the item already has a mod of the same group. Crystallisation omens
  pick the removed side.
- Essence of the Abyss adds "Mark of the Abyssal Lord"; a bone later replaces the Mark first, with a desecrated
  mod "of a higher tier" (poe2wiki). Fracturing with the Mark on the item: the Mark can't be... (see wiki) — used as a
  1-in-3 fracture trick by guides (mobalytics SSF crafting).
- Essence of the Breach (1.0): +20% maximum quality as a fractured mod (rings/amulets).
- Forgemaster's Bench (renamed from Reforging Bench in 1.0): 3 of the same essence → 1 of the next tier;
  3 Greater → 1 Perfect (poe2wiki Recipe).

## Alloys (Runes of Aldur, still in 1.0; poe2db tables)
Work like a Perfect Essence: remove a random mod, add a guaranteed (often two-line) crafted mod. Crystallisation
omens apply. 13 alloys (Runic, Adaptive, Protective, Expansive, Swift, Cyclonic, Prismatic, Mystic, Sovereign,
Celestial, Transcendent, The Runebinder's, The Runefather's). 1.0: Celestial on martial weapons gives crit chance
instead of attack speed (dadsofexile summary of the notes) — poe2db may lag.

## Desecration (Abyss)
- Bones: Jawbone = weapon or quiver, Rib = armour, Collarbone = amulet/ring/belt, Preserved Cranium = jewel,
  Vertebrae = waystone. Gnawed: item level ≤ 64. Preserved: any item level. Ancient: minimum mod level 40
  (game text).
- A bone adds one unrevealed desecrated mod to a Rare. If the item has 6 mods, a random mod is removed first and
  the new one takes that side (mobalytics quoting the game; conquestcapped). With only one side open it goes there.
- Reveal at the Well of Souls: pick 1 of 3 offered mods from the item's desecrated pool (domain "desecrated"
  in mods.json, including Amanamu / Kurgal / Ulaman mods).
- An item with a desecrated mod (revealed or not) can't be desecrated again (poe2wiki), except Unstable
  Desecration with a Preserved Cranium on jewels.
- Desecrated mods can't be fractured (1.0).

## Fluxes (1.0)
Blazing / Chilling / Crackling / Void Flux: turn one random elemental resistance mod into fire / cold /
lightning / chaos resistance; can't make two of the same type (1.0 notes).

## Catalysts
Quality of one type on a ring or amulet (another type replaces it). The quality boosts matching mods, and an
Omen of Catalysing Exaltation spends it on the next Exalted Orb to raise the chance of that mod type. The size of
the boost isn't published; the guide treats it as unknown and doesn't count on it.

## League: Reforging (Conquerors of Wraeclast, 1.0)
Forgemark a mod → the Reforging Bench turns it into a random *fractured* mod from the normal pool (Greater
Forgemark min level 35, Perfect 50). Not on an item that already has a fractured mod. Bloodmark: one exclusive
suffix. Upgrading Forgemark: one tier up (item level ≤ 35). Materials by slot (gamertagmythras summary of the notes).

## Removed / not in PoE2 1.0
Recombinator (removed in 0.5), Orb of Scouring, Orb of Alteration, the Chaotic waystone omens.

## Sources
poe2db.tw (item headers and essence/alloy tables), poe2wiki.net (Essence, Desecrated modifier, Mark of the
Abyssal Lord, Hinekora's Lock, Recipe), mobalytics.gg (essences, abyss crafting, SSF crafting, omen crafting),
conquestcapped.com (desecration, omens list 1.0), gamertagmythras.com and dadsofexile.com (1.0 crafting changes),
game8.co (omen availability), Craft of Exile (weights; Scouring/Alteration removal).
