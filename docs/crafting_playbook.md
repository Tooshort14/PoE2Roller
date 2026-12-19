# PoE2 crafting playbook (1.0, Conquerors of Wraeclast)

How the crafts people actually make are built, written as reusable techniques: what each one does, why it
works, and which items it carries over to. The Craft planner's rules come from here. Game rules and sources
are in `crafting_mechanics.md`; this file is the "how".

Research: December 2026, from the 1.0 guides of mobalytics (PaintMaster, lolcohol), rankedboost slot guides,
guides-factory (body armour), conquestcapped, poe2wiki (read in the app's browser), poe2db and the 1.0 patch notes.

## 1. The universal skeleton

Almost every meta craft, on every slot, is the same five beats:

1. **Base.** Highest item level that unlocks the tiers you need: 82 for armour, boots and martial weapons
   (T1 resistances, 35% movement speed), 81 for caster weapons, 75 for most amulets, 65 for Well of Souls lich
   options. Pick restricted bases when they exist: a Gelid Staff only rolls cold spell levels, so "+levels"
   always lands on the type you want.
2. **Seed on magic.** Transmute (+ Augment) until the magic item shows the 1 or 2 hardest stats. Misses cost a
   cheap base, never an expensive fix later. Trade shortcut: buy the magic base that already has the T1 stat.
3. **Go rare with a guarantee.** Essence (Greater/normal: magic to rare + a known mod) or Regal. Perfect Regal
   (minimum mod level 50) when the third mod matters.
4. **Fill.** Exalted Orbs; side omens steer them; Omen of Greater Exaltation adds two at once, and with a
   side omen they both land on that side ("two suffixes with min level 50").
5. **Fix and finish.** Misses are repaired with targeted removal (side Annulment, side Erasure + Chaos,
   Whittling), Perfect essences, or desecration on the last open slot. Divine for numbers, Vaal last.

Transfers everywhere: the same beats make a +3 spell amulet, a 35% boots, a phys bow or an ES chest; only
the stats, the essence and the bone change.

## 2. Techniques

### 2.1 Seed hardest-first
Put the rarest must-have on the magic item first (the planner's "hard" seed). A miss then costs one base, not
an annul loop on a rare. Example: boots keep a base only if Transmute rolled 35% movement speed; amulets only
if it shows +3 spell levels. Applies to: any item with one rare must-have (MS, +levels, T1 flat ES/life).

### 2.2 Magic Augment/Annul loop
On a magic item, Augment and Annul until both slots hold T1 stats you want (guides-factory Vile Robe: "T1 flat
or % ES plus a resistance"). Cheap because Annulment on a 2-mod magic item has a 50% chance to hit the bad one.
Applies to: expensive bases where restarting is worse than annulling.

### 2.3 Essence for the guaranteed third mod
Greater Essence of X makes the item rare and adds X. Use it when X is a stat you need and its tier is good
enough; it replaces the Regal gamble. Life, ES (Enhancement), resistances (Insulation/Thawing/Grounding/Ruin),
phys (Abrasion), attack speed (Haste), crit (Seeking), spell damage (Sorcery). Applies to every slot the
essence lists. Don't burn resistance essences on high-end bases where a T1 roll is the point.

### 2.4 Side omens on Exalts, two at a time
Sinistral/Dextral Exaltation forces the side; Greater Exaltation adds two. Use side omens when one side still
needs stats and the other is done. Rule of thumb from the chest guides: spend omens only on the last missing
mods; plain orbs until then.

### 2.5 Targeted removal
- **Side Annulment** (Sinistral/Dextral): removes only that side. With fractured mods or a full good side it
  becomes deterministic (isolation, 2.9).
- **Side Erasure + Chaos**: swaps a random mod of that side for a new random mod (the craft keeps moving).
- **Whittling + Chaos**: removes the lowest-LEVEL mod (mod level, not tier). Plan junk to be the lowest level;
  level-82 mods are never whittled first, so high-ilvl T1s are safe.
- **Omen of Light + Annulment**: removes only the desecrated mod (so you can desecrate again).

### 2.6 Perfect essence swap (Crystallisation)
Perfect essences and alloys remove a random mod and add a guaranteed one; Sinistral/Dextral Crystallisation
limits the removal to that side. Use it to swap the one bad mod on a side. Also the only source of some stats
(Perfect Essence of the Body's % max Life on chests, Hysteria's crit damage on gloves).

### 2.7 Desecrate the last open slot (the 1.0 finisher)
Leave one slot open, use the bone with a Necromancy omen for that side, reveal and pick 1 of 3. Faction omens
(Liege = Amanamu, Sovereign = Ulaman, Blackblooded = Kurgal) force a lich line on weapons and jewellery only.
Echoes when hunting one specific line: the reroll gives three new options and the first three are gone (owner checked in game, 2026-12-18). Applies to: ES/life chests (hybrid %ES, Spirit), boots (a resistance),
rings/amulets (Kurgal/Ulaman lines), bows/spears (Amanamu attack lines), staves/wands.

### 2.8 Well of Souls blocker (1.0)
When the next Exalt has to hit one stat on a side, desecrate that side and reveal a heavy unwanted mod of the
same side (life, thorns) as a blocker: its mod group can't roll again, so the Exalt's odds go up. Remove the
blocker afterwards with Omen of Light + Annulment (or leave it if the item is finished). Used in guides-factory's
Sleek Jacket and Slipstrike Vest prefix loops. Old version (desecrate to dodge a Fracturing Orb) is dead in 1.0:
desecrated mods don't count toward the 4 fracturable mods.

### 2.9 Isolation
Remove every outcome but one: a fractured mod can't be removed, a side omen shuts the other side, a Perfect orb
shuts low tiers, a blocked mod group can't roll. When only one outcome is left, the step is deterministic.

### 2.10 Abyss Mark replacement
Essence of the Abyss puts Mark of the Abyssal Lord on the item (removing a mod; Crystallisation picks the side).
The next bone always replaces the Mark with a higher-tier desecrated mod, so desecration works on a full item
without losing a random good mod.

### 2.11 Fracture early, build around it (endgame)
At 4 regular mods with one T1 worth locking, a Fracturing Orb locks a random one (1 in 4 in 1.0). Build the rest
around whatever got locked; discard the base if it locked junk. High-value chests and weapons.

### 2.12 League: Forgemarks (Conquerors of Wraeclast) — poe2db item texts, read 2026-12-19
How it works: right-click a material, left-click the item and select the lines to replace; they become Forgemarks
(each line keeps its stats until you reforge). One material covers every line you select, up to all six (owner, in
game, 2026-12-19; poe2db's text says "a modifier"). At the
Reforging Bench every Forgemark turns into a new random modifier from the item's normal pool, and the new line is
Fractured. An item that already has a Fractured modifier can't be Forgemarked, so it's one reforge per item.
| Item type | Forgemark (max item level 64) | Greater (new line level 35+) | Perfect (new line level 50+) |
|---|---|---|---|
| Weapon or Quiver | Crimson Iron | Sanguine Iron | Sovereign Iron |
| Armour or Belt | Scarlet Hide | Incurable Hide | Undying Hide |
| Amulet or Ring | Vermilion Gold | Auric Gold | Eternal Gold |
| Jewel | Raw Bloodstone | - | - |
- **Upgrading Forgemarks** (Acts 1-2, items up to item level 35): Sanguar Resin (weapon/quiver), Sanguar Thread
  (armour/belt), Sanguar Oil (amulet/ring). The marked modifier goes up one tier instead of rerolling.
- **Bloodmarks** (Bloodvials): replace a suffix of your choice; at the bench it becomes an exclusive Bloodforged
  modifier (often a skill-granting one, like "Trigger Flesh Chunks on Kill"). Only one Bloodmark per item. Bloodvial
  of Komaki (weapon), Eldra (armour), Rithva (amulet or ring), Sevira (amulet or belt). Third-party guides say
  minimum modifier level 65. Bloodmarks and Forgemarks can go on the same item before one reforge (the sword post).
- Confirmed by the owner in game (2026-12-19): you pick which lines get marked (one or all of them); the reforge
  gives no choice, every new line is random.
- Planner: Forgemark/Greater/Perfect on every junk line of a full item (one material in all), and Upgrading
  Forgemarks on low-level items. Bloodforged modifiers aren't in the planner's data yet.

## 3. Item recipes (what the meta makes, built from the techniques)

| Item | Seed | Rare | Fill | Finish |
|---|---|---|---|---|
| ES chest (Vile Robe 82) | T1 flat/% ES + res (2.1/2.2) | Perfect Regal or Greater Enhancement | Exalts, Dextral + Greater for res | Desecrate prefix (Sinistral Necromancy) for hybrid %ES or Spirit (2.7); blocker loop (2.8) |
| Life/armour chest | flat life | Regal (or Essence of the Body if % max Life isn't wanted) | Exalts | Perfect Essence of the Body for % max Life (2.6); only one essence mod per item |
| Boots (Drakeskin 82) | 35% MS on Transmute (2.1) | Essence of the Body / Perfect Regal | Exalts, Greater for last two | Desecrate suffix (Dextral Necromancy) for a resistance |
| Phys bow/spear | phys prefix on Transmute | Perfect Regal | Perfect Exalts, Greater for two | Erasure + Chaos on a bad line; Jawbone + Liege for Amanamu |
| Caster staff/wand | +levels (restricted base) | Perfect Regal / Sorcery | Exalts | Desecrate; Perfect Essence of Sorcery (+2 levels on wands) |
| +3 spell amulet (Solar 75) | +3 levels on Transmute | Perfect Regal | Exalts | Collarbone + Sovereign/Blackblooded |
| Resistance ring (Biostatic 82) | a resistance | Perfect Regal | Exalts, Greater | Collarbone + Blackblooded (Kurgal resistances) |
| Life/res amulet (Bloodstone 65) | a resistance, no flat life | Essence of the Body | Exalts | Collarbone + Sovereign |

## 4. What the planner does with this (1.0)
- Seeds hardest-first, essences for the third mod, side omens and Greater Exaltation, targeted fixes: done.
- Essence-only stats (Perfect essences, alloys, specials): done.
- Desecration: last-slot finisher (2.7), lich-only stats pickable, blocker (2.8), Light retry and Echoes when the
  math says so, Necromancy and faction omens, Abyss Mark (2.10). Never on a full item otherwise. Putrefaction: no.
- Forgemarks (2.12) and the fracture step (2.11): done, only when they price out cheapest.
- Buying instead of rolling: the planner reads live trade prices (instant-buyout listings) for the white base and
  for a magic base that already has the rarest stat (card D), and says which is cheaper.

## 5. Base item level is a cost lever (live check, 2026-12-18)
High item level white bases are priced on their level, not their type: white Gold Rings were ~100-170 ex at item
level 82+ and ~1 ex at 75+. Two rules the planner now uses:
- **Needed item level** = the highest mod level among every tier you accept. At that level every accepted tier can
  still roll and the odds are the same or better (fewer high-level junk mods), so it's always safe to buy there.
  Example: life T1-T2 on a ring needs 54, but fire res T1 needs 82, so a T1-T2 fire res ring still needs 82.
- **Lowest item level** = the level where every stat still has at least one accepted tier (its top tier is out of
  reach). The odds get worse (fire res T2-only on a 71+ ring: ~1.6x rarer), but the base can be 100x cheaper. The
  planner works out a full route on those bases (card L) and lets the cost decide.
- A Well of Souls (lich) stat needs item level 65+ whatever the other stats are.

Takeaway for any craft: loosening the stat whose T1 needs the highest item level often pays twice: likelier hits
and much cheaper bases. The planner's "Money saver" tip names the rarest stat.

## 6. Confirmed details (2026-12-19)
- Well of Souls options (Craft of Exile's emulator): of the three options, 1 is a lich mod 80% of the time, 2 are
  15%, 3 are 5%; lich mods are equally likely (no weight data); the rest are the item's normal mods at their
  weights, an Ancient bone leaving out normal tiers below level 40. A faction omen fixes the first lich pick's
  faction. Lich mods only exist from item level 65.
- Bones: Rib for all armour, shields and foci; Jawbone for weapons and quivers; Collarbone for amulets, rings and
  belts; Cranium for jewels; Spine for waystones. Faction omens (Liege, Sovereign, Blackblooded) work on weapons
  and jewellery only, not on armour or foci (owner's search; matches the planner).
- Forgemarks (owner, in game): one Forgemark = one attempt, marking as many lines as that Forgemark allows (up to
  six); a fractured item can't be marked.
- Craft of Exile has no weight estimates for desecrated mods yet: every one is listed at 1 (main site 1.0 data,
  248 desecrated mods).

## 7. Lessons from real player crafts (Reddit posts the owner sent, 2026-12-19)
Six recent 1.0 crafts plus one older (pre-1.0) bow. The repeated pattern: **start from a drop or base with the 2-3
hardest mods already on it, fill with Greater/Perfect Exalts, then finish with desecration and a Forgemark.**
- **Ancient bone + Abyssal Echoes as a targeted slam for a normal mod** (two posts: T1 hybrid life/armour/evasion on
  a body armour, T3 then rerolled to T1 life on boots). The Well also offers normal mods, and the Ancient bone cuts
  every tier below level 40, so it works like a 3-choice Perfect slam with a reroll. Confirms that Echoes replaces
  the first set (the boots player gave up a T3 life for the reroll).
- **Forgemark last, on the weakest line** (body armour: a T6 line swapped by a Perfect Forgemark for T3 cold res;
  maul: the last junk suffix). Forged lines show a "CoW" tag in game.
- **Perfect essence to swap one junk mod** (maul: Perfect Essence of Battle took off a mana suffix).
- **Bloodvials go with a Forgemark** (sword: Sanguine Iron + Bloodvial of Komaki on two marked lines gave a better
  lightning roll plus "Trigger Flesh Chunks on Kill", a skill-granting exclusive suffix, both tagged CoW).
- **Upgrading a mod at low item level** (campaign staff, item level 29: "+1 level into +2", tagged CoW): most likely
  the low-level Forgemark. Not modelled yet.
- Older bow (0.x, Twice Corrupted): quality exceptional base, annul as magic down to crit then fracture it, chaos
  for the next T1, desecrate a blocker, Perfect Exalt + Whittling, Light then re-desecrate for a T1 prefix. Same
  techniques as 2.5, 2.8, 2.11.
Planner change from this: routes now also try Ancient bone + Echoes together, and desecration followed by a Perfect
Forgemark. On a boots goal (T1 MS, T1 life, two T1-T2 res) these came out about 3x and 4x cheaper than Exalts alone.

## 8. Audit: every crafting item on poe2db vs the planner (2026-12-19)
Source: poe2db Stackable Currency (164), Omen (50), Essence (95), Forgemarks, Bloodmarks pages.
In the planner: Transmute/Augment/Regal/Exalted/Chaos (+Greater/Perfect), Annulment, Divine (optional finish),
Hinekora's Lock, Fracturing Orb, all essences incl. Perfect, corrupted (Hysteria, Delirium, Horror, Insanity),
Abyss, Breach and the Alloys; bones (Gnawed/Preserved/Ancient), Well of Souls; omens: side Exaltation, Greater
Exaltation, side Annulment, side Erasure (Chaos), Whittling, side Coronation (Regal), side Crystallisation,
side Necromancy, Abyssal Echoes, Light, Liege/Sovereign/Blackblooded; Forgemarks (all tiers), Upgrading
Forgemarks, Bloodmarks (Bloodforged mods).
Not in the planner yet (crafting-relevant):
- Omen of Greater Annulment (Annulment removes two mods).
- Omen of Homogenising Exaltation / Coronation (adds a mod of the same type as one already on the item).
- Omen of Catalysing Exaltation (uses up Catalyst quality on jewellery to favour that mod type) + Catalysts.
- Orb of Alchemy with Sinistral/Dextral Alchemy (rare with the most prefixes or suffixes).
- Omen of Sanctification (Divine Orb sanctifies a rare).
- Vaal/corruption finishes (Vaal Orb, Architect's Orb, Crystallised Corruption, Orbs of Sacrifice, Vaal Infusers):
  the app has a separate Vaal page; the planner stops before corruption.
- Arcane Fluxes (Blazing / Chilling / Crackling / Void Flux): turn a random Fire, Cold or Lightning resistance mod on
  a magic or rare item into the equivalent resistance of their element (Void: chaos). A cheap fix for a wrong
  resistance.
- Altered Collarbone (Breach): desecrates a rare amulet, ring or belt with a chance for Otherworldly modifiers
  (poe2db lists 4 amulet, 16 ring, 16 belt ones).
- Bloodstone of Sevira: a Bloodmark for rare jewels (no jewel Bloodforged mods found in the game data yet).
- Excluded by the owner: Omen of Putrefaction.
Not rare-mod crafting (left out on purpose): quality currencies and Vaal Infusers, Artificer's Orb, Jeweller's
Orbs, gem Fluxes, Orb of Extraction, Starlit Ores (Verisium Anvil uniques), Liquid emotions, Core Destabiliser,
Ancient Infuser, Chance/Vaal Cultivation, Rogue's Marker, Expedition artifacts and coinage.

## 9. Crafted modifiers: one per item (poe2db keyword + owner, 2026-12-19)
Every essence mod (normal, Greater, Perfect, corrupted, Alloys, Essence of the Abyss's Mark) is a Crafted modifier,
and an item can have only one, unless a socketed augment says it allows two. So: one essence per item. Plan the
essence for the stat only an essence gives; everything else comes from orbs, the Well of Souls or Forgemarks.
Two essence-only stats on one item can't be made (without that augment).
Other rules confirmed from poe2db keywords: Minimum Modifier Level currency can't be used on items below that item
level; desecrating a full item is allowed by the game (removes a random mod) but the owner keeps it off; Mark of
the Abyssal Lord turns into a higher-tier unrevealed mod (owner: higher tiers offered); Sanctify multiplies every
mod's values by 78-122% and locks the item; Omen of Homogenising Exaltation no longer drops since 0.4 (owner).

## 10. Research pass 2026-12-19: rules checked, sources, confidence
Sources read: poe2db Keywords (920 entries; crafting ones), Crafting, Omen (50), Stackable Currency (164), Essence,
Forgemarks, Bloodmarks pages; poe2wiki Desecrated modifier; Craft of Exile's emulator code (poe2.js/package.js);
ConquestCapped (crafting, mod weights, fractured reforging, 1.0 patch notes), Mythras 1.0 crafting guide,
Mobalytics (SSF crafting, abyss crafting), guides-factory 1.0 amulet craft, owner's in-game answers and Reddit posts.

Confirmed (two or more sources agree, or the owner saw it in game):
- Orb tiers and minimum modifier levels; such currency can't be used below that item level; a mod whose best tier is
  under the floor still rolls its best tier. Side chosen by total side weight; Greater Exaltation = two draws in a row.
- One crafted mod per item (essences, Alloys, Abyss Mark); desecrated mods are not crafted. Use a Regal, not an essence,
  when a Perfect essence comes later.
- Desecration: three options; at least one Well-only mod on item level 65+ when the type has one for that side
  (poe2wiki), more possible (Craft of Exile: 1/2/3 = 80/15/5%); the rest are normal mods at normal weights; armour has
  no Well-only prefixes. Echoes: one reroll, new set replaces the old (owner). One desecrated mod per item. Faction
  omens: weapons and jewellery only. Bones don't work on corrupted or sanctified items. Abyss Mark: never fracturable;
  the bone that replaces it gives higher tiers (owner; modelled as a level 40 floor).
- Whittling removes the lowest MODIFIER LEVEL mod (not tier): a junk mod of a higher level than your stat protects
  the junk and hits your stat.
- Forgemarks: you choose the lines, the result is random and fractured; one reforge per item; one material covers all
  marked lines (owner; ConquestCapped says one per line). Bloodmarks: one suffix, one per item, item level 65+.
- Fluxes: Blazing/Chilling/Crackling/Void turn one random other-element resistance into theirs (same tier).
- Sanctify (Omen of Sanctification + Divine): every mod x0.78-1.22, item locked. Divine first.
- Quality cap 50%; Catalysts boost matching jewellery mods; Essence of the Breach gives +20% max quality as a
  fractured crafted mod (blocks Forgemarks and the one crafted slot).
Estimates the planner still relies on: Craft of Exile weights; Well of Souls split 80/15/5; equal odds among
Bloodforged mods; Abyss Mark floor 40; Flux tier mapping by rank.
Open: Altered Collarbone's Otherworldly odds; Catalysing Exaltation's exact boost; Greater Annulment and Alchemy
omens not yet modelled (rarely the cheapest).
