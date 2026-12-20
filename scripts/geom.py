# Copyright 2026 Evaggelos Balaskas
# SPDX-License-Identifier: GPL-2.0-or-later
"""Geometry of the Ergo TKL, layout v7 (single source of truth).

Units: the layout grid is in U (19.05 mm), everything else in mm, y pointing
down (towards the typist). Both halves share one grid, the one of the joined
keyboard; on the boards and drawings the right half is moved HALF_GAP to the
right. The rows are level: each half is its own board, so the angle between the
halves (SPLAY each) is set on the desk, not in the files.

Each key in K has l (label), x, y, w (grid), g ("L"/"R" half), gx, gy (centre,
mm) and a (rotation, always 0; kept for the scripts that turn parts).

The inner edge of each half follows the steps between the keys (SPLIT), so the
halves fit together like puzzle pieces; magnets in the walls hold them.
"""
import math

PITCH = 19.05
HALF_GAP = 40.0            # right half moved by this much on the boards and drawings
SPLAY = 17.1               # reference angle of each half on the desk, deg

# Case outline beyond the key cells
PAD_BACK = 14.5            # room for the USB-C receptacles behind the F-row
PAD_FRONT = 13.0           # room for the inner front foot next to the Space stabiliser
PAD_SIDE = 10.5
INNER = 3.5                # inner edge: 7 mm between the inner keys when joined
JOIN_TOL = 0.15            # per half, so that two printed edges slide together
WALL_PCB = 6.5             # case outside to the PCB edge: 6 mm wall + 0.5 mm clearance
PCB_IN = -0.3              # PCB edge beyond the inner key cells (the socket pads need 0.3 mm more)
PCB_STEP = 2.55            # PCB edge from a step of the split line (the switches above and below a
                           # step are 5 mm apart, so the two walls there are thinner, 1.9 mm)
# Split line between the halves: (row y, x) in U, square steps between the rows
SPLIT = [(0, 6.0), (2.5, 6.5), (3.5, 6.75), (4.5, 7.25), (5.5, 6.75)]
X_OUT = {"L": -1.25, "R": 16.25}       # outer key cell edges, U
ROWS_END = 6.5                         # front edge of the bottom row, U

# Feet: M6 heat-set inserts inside the case corners; the PCB has a cut-off corner there
FOOT_IN = 6.0              # insert centre from both case edges
FOOT_R = 6.0               # boss radius
FOOT_CLEAR = 0.5           # boss to PCB

# Magnets (6 x 2 mm discs) in the inner walls: height of the rows, U
MAGNET_Y = (0.5, 3.0, 6.0)

# Connectors on the back edge (mouth flush with the PCB edge): x in mm, grid
LINK_X = {"L": 6.0 * PITCH - 20.0, "R": 6.0 * PITCH + 20.0}
USB_X = 9.75 * PITCH       # between F9 and F10


def _keys():
    K = []

    def add(label, x, y, w, g):
        K.append(dict(l=label, x=x, y=y, w=w, g=g))

    def row(y, items, nl):
        x = 0.0
        for i, s in enumerate(items):
            p = s.split("|")
            w = float(p[1]) if len(p) > 1 else 1.0
            add(p[0], x, y, w, "L" if i < nl else "R")
            x += w

    add("Esc", -1.25, 0, 1, "L")
    for i in range(6):
        add("F%d" % (i + 1), i, 0, 1, "L")
    for i in range(6):
        add("F%d" % (i + 7), 6.75 + i, 0, 1, "R")
    for i, l in enumerate(["PrSc", "ScLk", "Pause"]):
        add(l, 13.25 + i, 0, 1, "R")
    for i, l in enumerate(["Home", "PgUp", "PgDn", "End"]):
        add(l, -1.25, 1.5 + i, 1, "L")
    row(1.5, ["`", *"1234567890-=", "Bksp|2"], 6)
    row(2.5, ["Tab|1.5", *"QWERTYUIOP[]", "\\|1.5"], 6)
    row(3.5, ["Caps|1.75", *"ASDFGHJKL;'", "Enter|2.25"], 6)
    row(4.5, ["Shift|2.25", *"ZXCVBNM,./", "Shift|1.75"], 6)
    row(5.5, ["Ctrl|1.25", "Fn", "Alt|1.25", "Win|1.25", "Space|2", "Space|2", "Menu", "Alt|1.25", "Ctrl|1.25"], 5)
    add("Del", 15.25, 1.5, 1, "R")
    add("Ins", 15.25, 2.5, 1, "R")
    add("Up", 14.25, 4.5, 1, "R")
    for i, l in enumerate(["Left", "Down", "Right"]):
        add(l, 13.25 + i, 5.5, 1, "R")
    for i, a in enumerate(K):
        for b in K[i + 1:]:
            assert not (a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"] and abs(a["y"] - b["y"]) < 1), (a, b)
    return K


def shift(g):
    return HALF_GAP if g == "R" else 0.0


def place(g, xu, yu):
    """Position (mm) and angle (deg, clockwise) of grid point (xu, yu) of half g."""
    return xu * PITCH + shift(g), yu * PITCH, 0.0


def split_line():
    """Split line from the back to the front case edge, grid, mm."""
    pts = [(SPLIT[0][1] * PITCH, -PAD_BACK)]
    for (_, xa), (y, xb) in zip(SPLIT, SPLIT[1:]):
        pts += [(xa * PITCH, y * PITCH), (xb * PITCH, y * PITCH)]
    return pts + [(SPLIT[-1][1] * PITCH, ROWS_END * PITCH + PAD_FRONT)]


def _sgn(g):
    return 1 if g == "L" else -1            # direction from the outer to the inner side


def inner_line(g, dx, dy):
    """The split line moved by dx out of half g, and its steps by dy into half g."""
    s, pts = _sgn(g), split_line()
    out = []
    for i, (x, y) in enumerate(pts):
        if 0 < i < len(pts) - 1:
            j = (i - 1) // 2 * 2 + 1                       # the step from pts[j] to pts[j + 1]
            grows = s * (pts[j + 1][0] - pts[j][0]) > 0    # wider in front of the step
            y += dy if grows else -dy
        out.append((x + s * dx, y))
    return out


def case_inner(g, tol=JOIN_TOL):
    """Inner case edge of half g, back to front, grid, mm."""
    return inner_line(g, INNER - tol, tol)


def case_outline(g, tol=JOIN_TOL):
    """Case outline of half g (sharp corners), grid, mm: the inner edge back to
    front, then the outer front and outer back corners."""
    e, o = case_inner(g, tol), X_OUT[g] * PITCH - _sgn(g) * PAD_SIDE
    return e + [(o, e[-1][1]), (o, e[0][1])]


def feet(g):
    """Foot insert centres of half g, grid, mm: [(name, (x, y))], outer ones first."""
    s = _sgn(g)
    e, o = case_inner(g), X_OUT[g] * PITCH - s * (PAD_SIDE - FOOT_IN)
    yb, yf = -PAD_BACK + FOOT_IN, ROWS_END * PITCH + PAD_FRONT - FOOT_IN
    return [("outer back", (o, yb)), ("outer front", (o, yf)),
            ("inner back", (e[0][0] - s * FOOT_IN, yb)), ("inner front", (e[-1][0] - s * FOOT_IN, yf))]


def pcb_outline(g):
    """PCB outline of half g, grid, mm: inside the case walls, each corner cut back
    round its foot boss (three sides of an octagon)."""
    s = _sgn(g)
    e = inner_line(g, PCB_IN, PCB_STEP)
    o = X_OUT[g] * PITCH - s * (PAD_SIDE - WALL_PCB)
    yb, yf = -PAD_BACK + WALL_PCB, ROWS_END * PITCH + PAD_FRONT - WALL_PCB
    F, R = dict(feet(g)), FOOT_R + FOOT_CLEAR
    q = R * math.tan(math.radians(22.5))

    def cut(name, sx, sy):
        """Corner cut; (sx, sy) points out of the board. From the side edge to the back/front edge."""
        cx, cy = F[name]
        return lambda xe, ye: [(xe, cy - sy * R), (cx - sx * q, cy - sy * R), (cx - sx * R, cy - sy * q), (cx - sx * R, ye)]
    ib = cut("inner back", s, -1)(e[0][0], yb)[::-1]
    jf = cut("inner front", s, 1)(e[-1][0], yf)
    of = cut("outer front", -s, 1)(o, yf)[::-1]
    ob = cut("outer back", -s, -1)(o, yb)
    return ib + e[1:-1] + jf + of + ob


def to_drawing(g, pts):
    """Grid points (mm) of half g in board/drawing coordinates."""
    return [(x + shift(g), y) for x, y in pts]


K = _keys()
for _k in K:
    _k["gx"], _k["gy"], _k["a"] = place(_k["g"], _k["x"] + _k["w"] / 2, _k["y"] + 0.5)
N_KEYS = {g: sum(k["g"] == g for k in K) for g in "LR"}
