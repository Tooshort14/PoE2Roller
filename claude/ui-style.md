# PoE Roller look and feel (keep this for PoE2 Roller)

The look carried over from the PoE1 Roller. `poe2_roller.py` holds the theme and the helpers below;
the screens themselves are still to be built. Use these values and helpers for every new screen.

## Overall feel

Dark, flat, calm. Near-black background, slightly lighter "cards" with a 1 px grey border, gold as the
single accent colour. Green / gold / red only for the run buttons and status. Small grey helper text everywhere,
(i) info icons with tooltips beside most options. Windows only, tkinter + ttk on the `clam` theme.

## Colours

| Name     | Hex       | Used for |
|----------|-----------|----------|
| BG       | `#14161a` | window and page background, header |
| CARD     | `#1c1f26` | card panels, unselected tabs |
| FIELD    | `#252932` | entries, text boxes, lists, plain buttons, selected tab |
| BORDER   | `#2e333d` | card borders (1 px), hover on plain buttons |
| TEXT     | `#e6e8ec` | normal text |
| MUTED    | `#8b919d` | helper text, labels like "X"/"Y", idle status, info icons |
| ACCENT   | `#c8a45c` | gold: card titles, selected tab text, focus outline, progress bar, tooltip border |
| GREEN    | `#5fbf7a` | Start button, success log lines, "running" status |
| RED      | `#e0605e` | Stop button, error log lines |
| BLUE     | `#6aa5e8` | info log lines |
| purple   | `#b48ef0` | "PAUSED" status |
| selection| `#3d5a80` | selected Treeview row, "pending" grid cell |

For an inventory-style grid of cells: pending `#3d5a80`, paused `#b48ef0`, working ACCENT, done GREEN,
off `#0e1013`, failed RED, empty `#1c1f26`, skipped `#5a606c`.

## Fonts

- Base: Segoe UI 10. Helper text: Segoe UI 9 (MUTED). Notes under labels: Segoe UI 8.
- Headings and card titles: Segoe UI Semibold 10 (cards, in gold, UPPERCASE text).
- App title in header: Segoe UI Semibold 16. Version label: Segoe UI 9, MUTED, top-right of header.
- Big status word (e.g. IDLE): Segoe UI Semibold 20. Stat numbers: Semibold 15 with a MUTED caption below.
- Regex, item text, log: Consolas 10 (regex box) / Consolas 9 (item, log, lists).

## Buttons (ttk styles)

| Style            | Look | Use |
|------------------|------|-----|
| `TButton`        | FIELD bg, TEXT, flat, padding 10x6; hover BORDER | everything ordinary (Pick, Test, Save...) |
| `Accent.TButton` | dark gold `#3a2f1b` bg, gold text, 1 px gold border; hover `#4d3d22` | the one important secondary action on a card |
| `Hero.TButton`   | solid gold bg, dark `#14161a` bold text, padding 18x9; hover `#e0bd78` | a single main call-to-action (welcome screen etc.) |
| `Start.TButton`  | GREEN bg, `#0c1a10` text, Semibold; hover `#78d193` | Start |
| `Pause.TButton`  | ACCENT bg, `#221a08` text; hover `#dcbc78` | Pause / Resume |
| `Stop.TButton`   | RED bg, `#240a0a` text; hover `#ea7977` | Stop |

Disabled buttons: CARD (or BORDER for run buttons) background, MUTED text.
Start / Pause / Stop sit in one row, equal width, Start on the left. Button text includes the hotkey, e.g. "Start (F9)".

## Inputs

- Entries / spinboxes / comboboxes: FIELD background, TEXT, BORDER outline that turns gold on focus.
- Mouse wheel does NOT change spinboxes or comboboxes (it scrolls the page instead).
- A number with a few places (Fast mode's speed): `Slider`, gold up to the knob, a dot for each place, arrow keys work, the wheel scrolls the page. What the
  place means stands above it on the right, what it leads to in a MUTED line under it.
- A choice of two to four that stay visible (Upgrades: Damage / Both / Survivability): small labels side by side, 1 px BORDER, the chosen one `#3a2f1b` with gold text.
- What stands behind a number: a little arrow `▸` / `▾` in ACCENT before the name (`_why_arrow`, `_why_show`). All start closed, a click opens a box under the row: `#171a20` with a
  BORDER edge, small gold heads (NEW, CHANGED, GONE, YOUR NUMBERS), the same columns as the row, "–" where a stat changes nothing. A button inside a line: `Small.TButton`.
- Boxes most players never need (Upgrades: own goals) stay behind one button in the card's corner; what they decide is visible without them.
- Combobox drop-down list: FIELD bg, selection gold with dark text.
- Checkbuttons / radiobuttons: 17 px indicator, FIELD when off, gold when on.
- Treeview: FIELD rows 24 px high, gold Semibold headings on CARD.
- Text boxes: flat, FIELD, padding 8x6, thin BORDER highlight that turns gold on focus (regex box).

## Layout

- Window 1300x940, centred, never larger than the screen (`fit_window`). Optional always-on-top.
- Letters grow with Windows' display scaling (125%, 150%), pixels don't: multiply widths and row heights by
  `ui_scale(self)`. Lists in a window that can get narrow: `fit_columns`. Pack the scroll bar and the main button first.
  Check with tests/smoke_window.py (needs a real window).
- `ttk.Notebook` tabs across the top, tab labels padded with two spaces each side ("  Settings  ").
  Tabs: CARD bg with MUTED text; selected tab FIELD bg with gold text.
- Each tab is a `ScrollFrame` (scrolls only when the window is too short) with 18x16 padding.
- Header on the Home tab: app name (16 pt), one MUTED line under it, version top-right.
- Suggested page layout: a narrow left column of setup cards with the Start / Pause / Stop row under them,
  and a wide right column for status, item text and the log. Use it where it fits; it is not required.
- Cards: `_card(parent, "TITLE")` = 1 px BORDER frame around a CARD frame with 14 px padding and a gold
  uppercase title. 12 px gap between cards.
- Screen-position rows: Label, "X" [entry 6] "Y" [entry 6] [Pick] [Find v]. A small note in brackets under the
  label when needed.
- Log: timestamp "HH:MM:SS  " then the message, coloured by tag (muted / green / red / gold / blue).

## Helpers to reuse

`fit_window`, `Tooltip` (dark popup, gold 1 px border, wraps at 330 px, 350 ms delay),
`InfoIcon` (17 px round "i", MUTED, turns gold on hover, click shows tooltip),
`tipped(parent, cls, tip, **kw)` (widget + info icon), `ScrollFrame`, `ItemCell` (an item in a list: name, small marks
beside it, notes under it; keeps to its column's width, so nothing is cut off), `App._card`, `App._stat`,
`App._tab` (new scrolling tab), `App._textbox`, `App._log`.
A text that wraps at the room it gets: `_fit_wrap(label)`, or `wraps_in(label)` for a label that fills its cell. Never set `wraplength` from the label's own `<Configure>` without it: at some
width the page jumps up and down without end.

## Wording style

Plain, short, second person: "Click Pick, then hover the target in-game." Every option has a tooltip that says
what it does and when to change it. Always show the at-your-own-risk notice about GGG's rules.
