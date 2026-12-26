"""
Auto-calibration: where the inventory and stash cells (and currency tab slots) are on screen, worked out from
the screen size instead of picking each position by hand.

Measured in the game (PoE2 1.0, 3440 x 1440, UI scale 100%, 2026-12-17): cell centres of the inventory's
top-left / bottom-right cell and of a quad stash tab's. The game draws its panels at a size set by the screen
height and pins the stash panel to the left edge and the inventory to the right edge, so for another screen:
    left panel:  x' = x * s,              y' = y * s
    right panel: x' = W - (REF_W - x) * s, y' = y * s           with s = H / REF_H * ui_scale
"""
REF_W, REF_H = 3440, 1440

# cell centres at the reference size: (first cell), (last cell)
INVENTORY = ((2613, 819), (3383, 1100))          # 12 x 5, right panel
QUAD = ((41, 189), (845, 992))                    # 24 x 24, left panel
_STEP_Q = (QUAD[1][0] - QUAD[0][0]) / 23
STASH = ((QUAD[0][0] + _STEP_Q / 2, QUAD[0][1] + _STEP_Q / 2),     # 12 x 12 in the same panel
         (QUAD[1][0] - _STEP_Q / 2, QUAD[1][1] - _STEP_Q / 2))

# Currency tab slots (lowercase name -> centre at the reference size). Measured on the owner's Currency tab: what holds something by reading it
# (17 and 26 Dec 2026), the empty slots from the faint picture of their orb in a full-size screenshot (26 Dec 2026). Only slots that belong to one
# currency: the two rows at the bottom take anything, so what lies there is somewhere else for every player.
_ORB_ROWS = {"orb of transmutation": 243, "orb of augmentation": 334, "regal orb": 422, "exalted orb": 510,
             "chaos orb": 598}
CURRENCY = {}
for _n, _y in _ORB_ROWS.items():
    CURRENCY[_n] = (87, _y)
    CURRENCY["greater " + _n] = (167, _y)
    CURRENCY["perfect " + _n] = (247, _y)
CURRENCY.update({
    "orb of alchemy": (356, 240), "vaal orb": (446, 240), "orb of annulment": (536, 240), "orb of chance": (356, 330),
    "fracturing orb": (446, 330), "divine orb": (527, 334), "mirror of kalandra": (400, 420), "hinekora's lock": (490, 420),
    "lesser jeweller's orb": (640, 240), "greater jeweller's orb": (723, 240), "perfect jeweller's orb": (804, 240),
    "artificer's orb": (801, 335), "arcanist's etcher": (618, 452), "armourer's scrap": (704, 456),
    "blacksmith's whetstone": (802, 457), "glassblower's bauble": (704, 544), "gemcutter's prism": (802, 545),
    "scroll of wisdom": (805, 658), "transmutation shard": (307, 774), "regal shard": (395, 774),
    "chance shard": (483, 774), "artificer's shard": (571, 774)})


# The Forgemaster's Bench: distances from the middle of what the inventory panel (INVENTORY_W wide) leaves free. Measured at
# the reference size on 22 Dec 2026; on other screens it's worked out from that, not measured.
INVENTORY_W = 884
BENCH = {"slot1": (-175, 928), "slot3": (175, 928), "btn": (0, 1152), "out": (0, 546)}


def orb_name(kind, tier="Orb"):
    """('Chaos', 'Perfect') -> 'perfect chaos orb'; ('Transmutation', 'Orb') -> 'orb of transmutation'."""
    base = {"Chaos": "chaos orb", "Regal": "regal orb", "Exalted": "exalted orb", "Divine": "divine orb",
            "Vaal": "vaal orb"}.get(kind) or f"orb of {kind.lower()}"
    return base if tier in (None, "", "Orb") else f"{tier.lower()} {base}"


def _scale(screen_w, screen_h, ui_scale=1.0):
    return screen_h / REF_H * (ui_scale or 1.0)


def left_point(x, y, screen_w, screen_h, ui_scale=1.0):
    s = _scale(screen_w, screen_h, ui_scale)
    return round(x * s), round(y * s)


def right_point(x, y, screen_w, screen_h, ui_scale=1.0):
    s = _scale(screen_w, screen_h, ui_scale)
    return round(screen_w - (REF_W - x) * s), round(y * s)


def grid(area, screen_w, screen_h, ui_scale=1.0):
    """((x1, y1), (x2, y2)): top-left and bottom-right cell centres for 'inventory', 'stash' or 'quad'."""
    ref = {"inventory": INVENTORY, "stash": STASH, "quad": QUAD}[area]
    fn = right_point if area == "inventory" else left_point
    return fn(*ref[0], screen_w, screen_h, ui_scale), fn(*ref[1], screen_w, screen_h, ui_scale)


def bench(screen_w, screen_h, ui_scale=1.0):
    """{"slot1", "slot3", "btn", "out": (x, y)}: the bench's left and right slot, Reforge button and the new item's slot."""
    s = _scale(screen_w, screen_h, ui_scale)
    mid = (screen_w - INVENTORY_W * s) / 2
    return {k: (round(mid + dx * s), round(y * s)) for k, (dx, y) in BENCH.items()}


def currency_slot(name, screen_w, screen_h, ui_scale=1.0):
    """A currency tab slot's centre on this screen, or None when it isn't known."""
    p = CURRENCY.get((name or "").lower())
    return left_point(*p, screen_w, screen_h, ui_scale) if p else None


def cells(area, screen_w, screen_h, ui_scale=1.0):
    """Every cell centre of an area: {(row, col): (x, y)}."""
    (x1, y1), (x2, y2) = grid(area, screen_w, screen_h, ui_scale)
    cols, rows = {"inventory": (12, 5), "stash": (12, 12), "quad": (24, 24)}[area]
    dx, dy = (x2 - x1) / (cols - 1), (y2 - y1) / (rows - 1)
    return {(r, c): (round(x1 + c * dx), round(y1 + r * dy)) for r in range(rows) for c in range(cols)}
