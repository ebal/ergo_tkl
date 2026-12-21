# Copyright 2026 Evaggelos Balaskas
# SPDX-License-Identifier: GPL-2.0-or-later
"""Generate the 3D-printed case, palm rests and switch plates from the KiCad board.

Usage: python3 scripts/gen_case.py [--pcb LEFT.kicad_pcb RIGHT.kicad_pcb] [--keys out/keys_kicad.csv] [--out out/case]

Writes, per half (left, right; the keyboard is split, each half is its own unit):
  case_<half>.stl        case: floor, walls, PCB posts, corner bosses, connector slots
  palm_rest_<half>.stl   palm rest, bolted under the front wall
  plate_<half>.dxf       1.5 mm switch plate (FR4, aluminium or steel) to have cut
  tent_wedge_<half>_<deg>deg.stl  snap-on magnetic wedge for one tent angle
                         (--tent, default 6 8 10), standing as it will on the desk
and assembly.step (every part in place, flat), tent_wedges.csv (heights) and
case_preview.png. Each STL is turned and moved to lie flat at the
origin, longest side along X. Needs cadquery; the preview needs matplotlib.

Design (board coordinates from KiCad, mm, y pointing down in the PCB file):
- The PCB sits in a pocket 0.5 mm larger than its outline, on posts that rise
  from the floor to the PCB bottom between the back-side parts (they carry the
  hot-swap sockets when you press switches in).
- The plate covers the whole case outline and is screwed to the wall tops (M2
  heat-set inserts). Plate top to PCB top is 5.0 mm, as the MX spec asks.
- The halves are joined by a cable between the link ports (USB-C receptacles on
  their back edges: J3 left and J2 right); the right half also has the USB-C to
  the computer (J1). Each port gets a slot in the back wall.
- The inner edges follow the steps between the keys and fit together; 6 x 2 mm
  disc magnets, glued into pockets in the inner walls, hold the halves joined flat
  on the desk. Two cone-shaped nubs on the left wall sit in recesses of the right
  one, so the halves cannot slide up, down or along the split.
- Tenting without tools: six more magnets per half sit in the underside (case
  corners, where the PCB is cut back, and the front of the palm rest) and face six
  in the top of a printed wedge. Two nubs on the wedge take the sideways load. The
  wedge is an open frame; its bottom is cut at the tent angle, so it stands flat on
  the desk and prints without supports. Dots on its top tell the angles apart.
- The palm rest is a tray for a glued-in cushion (leather or gel over foam), bolted
  to the case from below.
"""
import argparse, csv, math, os, re, sys

import cadquery as cq

import geom

# ---- parameters (mm) --------------------------------------------------------
CLEAR = 0.5            # PCB outline to the wall
WALL = 6.0             # wall thickness
MAGNET = (6.2, 2.1)        # every magnet pocket: diameter, depth (6 x 2 mm disc, glued)
MAGNET_Z = 7.0             # inner wall: pocket centre above the case bottom
NUB = (3.2, 1.8)           # alignment nub: radius at the wall, length; 45 deg cone, prints without support
NUB_PLAY = 0.1             # radial play of the nub in its recess when the walls touch
NUB_Z = 7.0
FLOOR = 3.0            # floor thickness
UNDER = 5.0            # floor top to PCB bottom: tallest back-side part is the USB-C (3.3)
PCB_T = 1.6
PLATE_GAP = 3.5        # PCB top to plate bottom (plate top to PCB top = 5.0, MX spec)
PLATE_T = 1.5
Z_PCB = FLOOR + UNDER                      # PCB bottom
Z_WALL = Z_PCB + PCB_T + PLATE_GAP         # wall top = plate bottom
Z_PLATE = Z_WALL + PLATE_T                 # plate top

POST_R = 1.75          # PCB support post radius
POST_AT = (-5.5, 5.5)  # post position in the switch frame (front view): clear of socket, LED, diode, holes
POST_KEEP = 0.6        # post to any back-side pad, hole or courtyard

M2_INSERT = (3.2, 4.5)     # plate screw insert hole: diameter, depth
M2_HOLE = 2.2              # plate screw hole
M3_INSERT = (4.0, 6.0)     # palm rest insert hole (in the case front wall, from below)
M3_HOLE, M3_HEAD = 3.4, (6.2, 1.8)   # palm rest tongue: clearance hole, counterbore
SCREW_PITCH = 42.0         # plate screws along the wall
PIN_HOLE = (3.4, 2.0)      # wedge nub holes in the case underside: diameter, depth
PIN_OFF = 6.5              # hole centre from the corner magnet (towards the case inside)
PIN_AT = ("outer back", "inner front")      # two nubs, as far apart as possible

WEDGE_BASE = 4.0           # wedge height on the tent axis (through the two outer corner magnets)
WEDGE_COL = 9.0            # radius of the columns at the magnets
WEDGE_WALL = 5.0           # width of the frame between them
WEDGE_IN = 0.5             # the wedge stays this far inside the case edge
WEDGE_PIN = (3.0, 1.6)     # nub: diameter, height

USB_SLOT = (13.0, 8.0)     # USB-C opening at the receptacle mouth (also notches the floor edge): width, height
USB_PLUG = (16.0, 10.0)    # opening through the wall itself, for the plug's moulded body: width, height
USB_PORTS = {"L": ["J3"], "R": ["J1", "J2"]}   # J1 to the computer, J2/J3 the link between the halves
USB_BODY_H = 3.26          # receptacle height below the PCB
BOOT_HOLE = 3.0            # floor holes under BOOTSEL / RESET (press with a pin)

PALM_DEPTH = 75.0
PALM_H = (22.0, 18.0)      # height at the case / at the front
PALM_GAP = 0.5
PALM_TRIM = 9.5            # palm rest ends stop this far from the PCB's side edges
PALM_TRAY = (3.0, 3.0)     # cushion recess in the palm rest: rim width, depth
TONGUE = (16.0, 3.0)       # palm rest tongue under the case: width, thickness
BED = 256.0
SHOW_GAP = 20.0            # assembly.step and preview: the right half drawn this much further right
SHOW = {"L": 0.0, "R": SHOW_GAP}

P = 19.05
SOCKET_BODY = (-8.6, -7.9, 7.4, -0.9)      # Kailh socket body, switch frame (as gen_kicad.py)

# ---- input --------------------------------------------------------------------
ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
ap.add_argument("--pcb", nargs=2, default=["out/ergo_tkl_left.kicad_pcb", "out/ergo_tkl_right.kicad_pcb"],
                metavar=("LEFT", "RIGHT"))
ap.add_argument("--keys", default="out/keys_kicad.csv")
ap.add_argument("--out", default="out/case")
ap.add_argument("--tent", nargs="+", type=float, default=[6, 8, 10], help="tent angles (deg) to make wedges for")
args = ap.parse_args()
os.makedirs(args.out, exist_ok=True)
pcb_text = {g: open(f).read() for g, f in zip("LR", args.pcb)}
keys = list(csv.DictReader(open(args.keys)))

def outline_polys(text):
    """Edge.Cuts segments chained into closed polygons."""
    segs = [tuple(map(float, m)) for m in re.findall(
        r'\(gr_line \(start ([-\d.]+) ([-\d.]+)\) \(end ([-\d.]+) ([-\d.]+)\)[^\n]*Edge\.Cuts', text)]
    polys = []
    while segs:
        s = segs.pop(0); poly = [(s[0], s[1]), (s[2], s[3])]
        while True:
            e = poly[-1]
            nxt = next((t for t in segs if abs(t[0] - e[0]) < 1e-6 and abs(t[1] - e[1]) < 1e-6), None)
            if nxt is None: break
            segs.remove(nxt); poly.append((nxt[2], nxt[3]))
        assert math.dist(poly[0], poly[-1]) < 1e-6, "open outline"
        polys.append(poly[:-1])
    return polys

PCB = {}
for g in "LR":
    polys = outline_polys(pcb_text[g]); assert len(polys) == 1, f"half {g}: {len(polys)} outlines"
    PCB[g] = polys[0]
assert max(x for x, _ in PCB["L"]) < min(x for x, _ in PCB["R"]), "left/right board files swapped"

# geom.py grid (mm) -> board coordinates: the boards are only moved, taken from the first key
_k0 = min(geom.K, key=lambda k: (k["gx"], k["gy"]))
_c0 = next(k for k in keys if k["half"] == _k0["g"] and k["label"] == _k0["l"])
ORG = (float(_c0["x_mm"]) - _k0["gx"], float(_c0["y_mm"]) - _k0["gy"])
def on_board(g, pts): return [(x + ORG[0], y + ORG[1]) for x, y in geom.to_drawing(g, pts)]
CASE = {g: on_board(g, geom.case_outline(g)) for g in "LR"}
for g in "LR":
    assert len(PCB[g]) == len(geom.pcb_outline(g)) and all(
        math.dist(a, b) < 0.002 for a, b in zip(PCB[g], on_board(g, geom.pcb_outline(g)))), "board file older than geom.py"

def footprints(text):
    """(ref, lib, layer, x, y, angle, body) of every footprint."""
    out = []
    for blk in text.split("\n  (footprint ")[1:]:
        m = re.match(r'"([^"]+)" \(layer "([^"]+)"\) \(at ([-\d.]+) ([-\d.]+) ?([-\d.]*)\)', blk)
        ref = re.search(r'fp_text reference "([^"]+)"', blk).group(1)
        out.append((ref, m.group(1), m.group(2), float(m.group(3)), float(m.group(4)), float(m.group(5) or 0), blk))
    return out
FPS = {f[0]: f for g in "LR" for f in footprints(pcb_text[g])}

def to_board(fx, fy, ka, x, y):
    """Footprint-local point to board coordinates (KiCad: angle CCW, y down)."""
    r = math.radians(ka)
    return fx + x * math.cos(r) + y * math.sin(r), fy - x * math.sin(r) + y * math.cos(r)

def key_point(k, x, y):
    """Point in a key's switch frame (front view) to board coordinates."""
    a = math.radians(-float(k["kicad_angle_deg"]))
    return (float(k["x_mm"]) + x * math.cos(a) - y * math.sin(a), float(k["y_mm"]) + x * math.sin(a) + y * math.cos(a))

# ---- 2D helpers (board coordinates) -----------------------------------------------
def rect(x0, y0, x1, y1): return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

def seg_dist(p, a, b):
    ax, ay = a; bx, by = b; px, py = p
    dx, dy = bx - ax, by - ay; L2 = dx * dx + dy * dy
    t = 0 if L2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)

def inside(p, poly):
    x, y = p; c = False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[i - 1]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1): c = not c
    return c

def poly_dist(p, poly):
    """Distance from p to polygon (0 inside)."""
    if inside(p, poly): return 0.0
    return min(seg_dist(p, poly[i], poly[i - 1]) for i in range(len(poly)))

def poly_edge(p, poly):
    """Distance from p to the edge of a polygon, negative outside."""
    d = min(seg_dist(p, poly[i], poly[i - 1]) for i in range(len(poly)))
    return d if inside(p, poly) else -d

# ---- CadQuery helpers: board (x, y) -> model (x, -y), z up -------------------------
def C(p): return (p[0], -p[1])
def vol(w): return sum(s.Volume() for s in w.solids().vals()) if w.solids().vals() else 0.0
def prism(poly, z0, z1): return cq.Workplane("XY").workplane(offset=z0).polyline([C(p) for p in poly]).close().extrude(z1 - z0)
def cyl(p, r, z0, z1): return cq.Workplane("XY").workplane(offset=z0).center(*C(p)).circle(r).extrude(z1 - z0)
def rounded(poly, off, z0, z1):
    return cq.Workplane("XY").workplane(offset=z0).polyline([C(p) for p in poly]).close().offset2D(off, "arc").extrude(z1 - z0)

# ---- corner magnets ----------------------------------------------------------------------
# geom.corners: outer back, outer front, inner back, inner front, inside the case corners.
CORNERS, PINS = {}, {}
for g in "LR":
    pts = geom.corners(g)
    CORNERS[g] = list(zip([n for n, _ in pts], on_board(g, [p for _, p in pts])))
    cx = sum(p[0] for _, p in CORNERS[g]) / 4; cy = sum(p[1] for _, p in CORNERS[g]) / 4
    d = PIN_OFF / math.sqrt(2)                          # towards the middle of the case
    PINS[g] = [(p[0] + math.copysign(d, cx - p[0]), p[1] + math.copysign(d, cy - p[1])) for n, p in CORNERS[g] if n in PIN_AT]

def edge_frame(g):
    """Frame on the straight front edge of the board of a half (its corners as if they
    were not cut off): origin a, unit t along the edge, unit outward normal
    n = (-t.y, t.x), length L."""
    y = max(q[1] for q in PCB[g])
    inner = on_board(g, geom.inner_line(g, geom.PCB_IN[g], geom.PCB_STEP))[-1][0]
    outer = min(q[0] for q in PCB[g]) if g == "L" else max(q[0] for q in PCB[g])
    x0, x1 = sorted((inner, outer))
    return (x0, y), (1.0, 0.0), (0.0, 1.0), x1 - x0         # the front is +y on the board
def ef(a, t, n, u, v): return (a[0] + t[0] * u + n[0] * v, a[1] + t[1] * u + n[1] * v)

def palm_spots(g):
    """Tongue positions (u along the front edge) and palm rest magnet positions."""
    a, t, n, L = edge_frame(g)
    u0, u1 = PALM_TRIM, L - PALM_TRIM
    tongues = [u0 + (u1 - u0) * f for f in (0.2, 0.8)]
    mags = [(u0 + 12, PALM_DEPTH - 12), (u1 - 12, PALM_DEPTH - 12)]
    return (u0, u1), tongues, mags

STAB_KEEP = {3.05: 3.0, 4.0: 2.6}          # as gen_kicad.py

# ---- obstacles under the PCB (for the posts) --------------------------------------
def obstacles():
    obs = []          # polygons in board coordinates
    for ref, lib, layer, fx, fy, fa, blk in FPS.values():
        for m in re.finditer(r'\(pad "[^"]*" (\w+) (\w+) \(at ([-\d.]+) ([-\d.]+) ?([-\d.]*)\) \(size ([-\d.]+) ([-\d.]+)\)(.*)', blk):
            kind, shape, px, py, pa, w, h, rest = m.groups()
            px, py, w, h = float(px), float(py), float(w), float(h)
            if kind == "smd" and "B.Cu" not in rest: continue
            r = max(w, h) / 2
            if kind == "np_thru_hole": r = STAB_KEEP.get(w, r)     # stabiliser screw heads
            obs.append([to_board(fx, fy, fa, px + dx, py + dy) for dx, dy in rect(-r, -r, r, r)])
        for m in re.finditer(r'\(fp_rect \(start ([-\d.]+) ([-\d.]+)\) \(end ([-\d.]+) ([-\d.]+)\)[^\n]*B\.CrtYd', blk):
            x0, y0, x1, y1 = map(float, m.groups())
            obs.append([to_board(fx, fy, fa, x, y) for x, y in rect(x0, y0, x1, y1)])
    for k in keys:
        obs.append([key_point(k, x, y) for x, y in rect(*SOCKET_BODY)])
    return obs

def post_ok(p, obs):
    for o in obs:
        if math.dist(p, o[0]) > 40: continue
        if poly_dist(p, o) < POST_R + POST_KEEP: return False
    return True

# ---- case -------------------------------------------------------------------------
def screw_spots(g, avoid):
    """Plate screw positions on the wall middle line, about SCREW_PITCH apart."""
    poly = PCB[g]; mid = CLEAR + WALL / 2
    # walk the outline offset by mid (corners as arcs are skipped: points on straight edges only)
    spots = []
    for i in range(len(poly)):
        a, b = poly[i - 1], poly[i]
        L = math.dist(a, b)
        if L < 20: continue
        if abs(a[0] - b[0]) < 0.01 and abs(a[0] - CASE[g][-1][0]) > 15: continue   # thin inner wall
        t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); n = (t[1], -t[0])
        if inside((a[0] + t[0] * L / 2 + n[0], a[1] + t[1] * L / 2 + n[1]), poly): n = (-n[0], -n[1])
        cnt = max(1, round((L - 20) / SCREW_PITCH))
        for j in range(cnt):
            u = 10 + (L - 20) * (j + 0.5) / cnt
            spots.append((a[0] + t[0] * u + n[0] * mid, a[1] + t[1] * u + n[1] * mid))
    out = []
    for p in spots:
        if any(math.dist(p, q) < 12 for q in avoid): continue
        if any(math.dist(p, q) < 25 for q in out): continue
        out.append(p)
    return out

def usb_slot(ref):
    ref, lib, layer, fx, fy, fa, blk = FPS[ref]
    mouth = to_board(fx, fy, fa, 0, 3.65)          # shell front, flush with the PCB edge
    d = (mouth[0] - fx, mouth[1] - fy); L = math.hypot(*d); d = (d[0] / L, d[1] / L)
    n = (-d[1], d[0]); w = USB_SLOT[0] / 2
    pts = [(mouth[0] + d[0] * u + n[0] * v, mouth[1] + d[1] * u + n[1] * v)
           for u, v in [(-1.0, -w), (CLEAR + WALL + 3, -w), (CLEAR + WALL + 3, w), (-1.0, w)]]
    zc = Z_PCB - USB_BODY_H / 2
    slot = prism(pts, zc - USB_SLOT[1] / 2, zc + USB_SLOT[1] / 2)
    # the plug's moulded body sits in the wall (the mouth is 6.5 mm behind its outer
    # face): open the whole wall thickness to USB_PLUG, starting at the wall's inner face
    W = USB_PLUG[0] / 2
    wide = [(mouth[0] + d[0] * u + n[0] * v, mouth[1] + d[1] * u + n[1] * v)
            for u, v in [(CLEAR - 0.01, -W), (CLEAR + WALL + 3, -W), (CLEAR + WALL + 3, W), (CLEAR - 0.01, W)]]
    z0, z1 = zc - USB_PLUG[1] / 2, zc + USB_PLUG[1] / 2
    assert z0 > 0.8 and z1 < Z_WALL - 1.2, f"USB_PLUG {USB_PLUG} leaves too little floor or wall top"
    return slot.union(prism(wide, z0, z1)), mouth

def slab(g, z0, z1):
    """Case outline between two heights: outer corners rounded, inner edge nearly sharp."""
    ox = CASE[g][-1][0]
    body = prism(CASE[g], z0, z1)
    body = body.edges("|Z").edges(cq.selectors.BoxSelector((ox - 1, -1e4, -1e3), (ox + 1, 1e4, 1e3))).fillet(geom.CORNER_IN)
    far = (ox + 2, 1e4) if g == "L" else (-1e4, ox - 2)
    return body.edges("|Z").edges(cq.selectors.BoxSelector((far[0], -1e4, -1e3), (far[1], 1e4, 1e3))).fillet(0.8)

def magnets(g):
    """Magnet pockets in the inner wall: (point on the case edge, unit x into the case)."""
    e, dx = geom.case_inner(g), -1 if g == "L" else 1
    out = []
    for yu in geom.MAGNET_Y:
        y = yu * P
        x = next(a[0] for a, b in zip(e, e[1:]) if a[0] == b[0] and a[1] + MAGNET[0] / 2 + 1 < y < b[1] - MAGNET[0] / 2 - 1)
        out.append((on_board(g, [(x, y)])[0], dx))
    return out

def nubs(g):
    """Where the alignment nubs (left) and recesses (right) meet the case edge."""
    e, out = geom.case_inner(g), []
    for yu in geom.NUB_Y:
        y = yu * P
        x = next(a[0] for a, b in zip(e, e[1:]) if a[0] == b[0] and a[1] + NUB[0] + 1 < y < b[1] - NUB[0] - 1)
        out.append(on_board(g, [(x, y)])[0])
    return out

def cone(p, r, length, into=0.0):
    """45 deg cone along +x (from the left half into the right one), base radius r at p."""
    s = cq.Solid.makeCone(r + into, r - length, length + into, cq.Vector(p[0] - into, -p[1], NUB_Z), cq.Vector(1, 0, 0))
    return cq.Workplane("XY").add(s)

def build_case(g, obs):
    body = slab(g, 0, Z_WALL)
    pocket = rounded(PCB[g], CLEAR, FLOOR, Z_WALL + 1)      # leaves the corner bosses: the PCB is cut back there
    body = body.cut(pocket)
    for p, dx in magnets(g):
        hole = cq.Workplane("YZ", origin=(p[0], -p[1], MAGNET_Z)).circle(MAGNET[0] / 2).extrude(dx * MAGNET[1])
        assert vol(body.intersect(hole)) > 0.999 * math.pi * (MAGNET[0] / 2) ** 2 * MAGNET[1], f"magnet {g} {p} not in solid wall"
        back = cq.Workplane("YZ", origin=(p[0] + dx * MAGNET[1], -p[1], MAGNET_Z)).circle(MAGNET[0] / 2).extrude(dx * 0.9)
        assert vol(body.intersect(back)) > 0.999 * math.pi * (MAGNET[0] / 2) ** 2 * 0.9, f"magnet {g} {p}: wall behind it too thin"
        body = body.cut(hole)
    for p in nubs(g):
        if g == "L":
            body = body.union(cone(p, *NUB).union(cone(p, NUB[0], 0.5, 0.0).translate((-0.01, 0, 0))))
        else:
            hole = cone(p, NUB[0] + NUB_PLAY, NUB[1] + 0.3)
            back = cq.Workplane("YZ", origin=(p[0] + NUB[1] + 0.3, -p[1], NUB_Z)).circle(NUB[0]).extrude(0.8)
            for w in (hole, back): assert vol(body.intersect(w)) > 0.999 * vol(w), f"nub recess {p}: wall too thin"
            body = body.cut(cone(p, NUB[0] + NUB_PLAY, NUB[1] + 0.3, 0.01))
    # PCB posts
    posts = []
    for k in keys:
        if k["half"] != g: continue
        p = key_point(k, *POST_AT)
        if post_ok(p, obs): posts.append(p)
    for p in posts: body = body.union(cyl(p, POST_R, FLOOR - 0.5, Z_PCB - 0.1))
    # magnets and wedge nubs (underside)
    for _, p in CORNERS[g]:
        over = cyl(p, MAGNET[0] / 2, 0, MAGNET[1] + 0.8)
        assert vol(body.intersect(over)) > 0.999 * vol(over), f"corner magnet {g} {p} not in solid"
        body = body.cut(cyl(p, MAGNET[0] / 2, -1, MAGNET[1]))
    for p in PINS[g]:                             # blind holes in solid floor
        hole = cyl(p, PIN_HOLE[0] / 2, -1, PIN_HOLE[1])
        assert vol(body.intersect(hole)) > 0.99 * math.pi * (PIN_HOLE[0] / 2) ** 2 * PIN_HOLE[1], f"pin hole {g} {p} not in solid"
        body = body.cut(hole)
    extra = {"usb": []}
    for ref in USB_PORTS[g]:
        slot, mouth = usb_slot(ref); extra["usb"].append(mouth)
        for _, p in CORNERS[g]:                      # the plug opening must not reach a corner magnet
            assert vol(slot.intersect(cyl(p, MAGNET[0] / 2 + 1.0, -1, MAGNET[1] + 0.8))) < 1e-3, \
                f"{ref}: USB-C opening hits the corner magnet at {p}"
        body = body.cut(slot)
    if g == "R":
        for ref in ("SW89", "SW90"):
            p = FPS[ref][3:5]; extra[ref] = p
            body = body.cut(cyl(p, BOOT_HOLE / 2, -1, FLOOR + 1))
    # palm rest: pockets for the tongues and M3 inserts in the front wall
    a, t, n, L = edge_frame(g)
    (pu0, pu1), tongues, _ = palm_spots(g)
    m3 = []
    for u in tongues:
        w = TONGUE[0] / 2 + 0.3
        body = body.cut(prism([ef(a, t, n, u + du, v) for du, v in [(-w, 0.7), (w, 0.7), (w, CLEAR + WALL + 5), (-w, CLEAR + WALL + 5)]],
                              -1, TONGUE[1] + 0.2))
        p = ef(a, t, n, u, CLEAR + WALL / 2); m3.append(p)
        body = body.cut(cyl(p, M3_INSERT[0] / 2, 0, TONGUE[1] + 0.2 + M3_INSERT[1]))
    # plate screws (M2 inserts from the top)
    screws = screw_spots(g, [p for _, p in CORNERS[g]] + m3 + extra["usb"])
    for p in screws: body = body.cut(cyl(p, M2_INSERT[0] / 2, Z_WALL - M2_INSERT[1], Z_WALL + 1))
    return body, dict(posts=posts, screws=screws, m3=m3, **extra)

def build_plate(g, screws):
    plate = slab(g, Z_WALL, Z_PLATE)
    cut = None
    def add(c):
        nonlocal cut
        cut = c if cut is None else cut.union(c)
    for k in keys:
        if k["half"] != g: continue
        add(prism([key_point(k, x, y) for x, y in rect(-7, -7, 7, 7)], Z_WALL - 1, Z_PLATE + 1))
        w = float(k["width_u"])
        if w >= 2:
            x = 11.938 if w < 3 else 19.05
            for sy in (1, -1):        # union of both orientations of the Cherry cutout
                for sx in (1, -1):
                    assert min(poly_edge(key_point(k, sx * (x + e), sy * 7.97), CASE[g]) for e in (-1.65, 1.65)) > 2.0, \
                        f"stabiliser cutout of {k['label']} too near the plate edge"
                    pts = [(sx * px, sy * py) for px, py in [
                        (x - 3.325, -5.53), (x + 3.325, -5.53), (x + 3.325, -2.3), (x + 4.2, -2.3), (x + 4.2, 0.5),
                        (x + 3.325, 0.5), (x + 3.325, 6.77), (x + 1.65, 6.77), (x + 1.65, 7.97), (x - 1.65, 7.97),
                        (x - 1.65, 6.77), (x - 3.325, 6.77)]]
                    add(prism([key_point(k, *q) for q in pts], Z_WALL - 1, Z_PLATE + 1))
                    add(prism([key_point(k, *q) for q in rect(6.9, -2.3, x - 3.3, 2.3)] if sx > 0 else
                              [key_point(k, *q) for q in rect(-x + 3.3, -2.3, -6.9, 2.3)], Z_WALL - 1, Z_PLATE + 1))
    for p in screws: add(cyl(p, M2_HOLE / 2, Z_WALL - 1, Z_PLATE + 1))
    return plate.cut(cut)

def build_palm(g):
    a, t, n, L = edge_frame(g)
    (u0, u1), tongues, mags = palm_spots(g)
    v0 = CLEAR + WALL + PALM_GAP
    # profile in (v, z): sloping top
    prof = [(v0, 0), (v0 + PALM_DEPTH, 0), (v0 + PALM_DEPTH, PALM_H[1]), (v0, PALM_H[0])]
    ang = math.degrees(math.atan2(t[1], t[0]))
    # build in a local frame: x = u, y = v (board-like, y down), then place
    loc = (cq.Workplane("YZ").polyline([(-v, z) for v, z in prof]).close().extrude(u1 - u0)
           .translate((u0, 0, 0)))
    loc = loc.edges("|X").edges(cq.selectors.BoxSelector((u0 - 1, -1000, 5), (u1 + 1, 1000, 100))).fillet(1.2)
    loc = loc.edges("|Z").fillet(8.0)
    # cushion recess: the same slope, PALM_TRAY[1] deep, with a rim all round
    rim, deep = PALM_TRAY
    zt = lambda v: PALM_H[0] + (PALM_H[1] - PALM_H[0]) * (v - v0) / PALM_DEPTH
    va, vb = v0 + rim, v0 + PALM_DEPTH - rim
    tray = (cq.Workplane("YZ").polyline([(-va, zt(va) - deep), (-vb, zt(vb) - deep), (-vb, 60), (-va, 60)]).close()
            .extrude(u1 - u0 - 2 * rim).translate((u0 + rim, 0, 0)).edges("|Z").fillet(6.0))
    loc = loc.cut(tray)
    for u in tongues:
        w = TONGUE[0] / 2
        tg = cq.Workplane("XY").box(TONGUE[0], v0 - 0.9 + 1, TONGUE[1], centered=(True, False, False)).translate((u, -(v0 + 1), 0))
        tg = tg.cut(cq.Workplane("XY").center(u, -(CLEAR + WALL / 2)).circle(M3_HOLE / 2).extrude(TONGUE[1] + 1).translate((0, 0, -0.5)))
        tg = tg.cut(cq.Workplane("XY").center(u, -(CLEAR + WALL / 2)).circle(M3_HEAD[0] / 2).extrude(M3_HEAD[1] + 0.5).translate((0, 0, -0.5)))
        loc = loc.union(tg)
    for u, v in mags:
        loc = loc.cut(cq.Workplane("XY").center(u, -(v0 + v)).circle(MAGNET[0] / 2).extrude(MAGNET[1] + 1).translate((0, 0, -1)))
    # local (u, -v) -> board: point = a + t*u + n*v; model y = -board y
    # local (x, y) = (u, -v); board = a + t*u + n*v with n = (-t.y, t.x); model y = -board y.
    # A turn by the model angle of t maps local x to t and local y to (-n.x, n.y).
    shape = loc.rotate((0, 0, 0), (0, 0, 1), math.degrees(math.atan2(-t[1], t[0]))).translate((a[0], -a[1], 0)).val()
    palm_mags = [ef(a, t, n, u, v0 + v) for u, v in mags]
    return cq.Workplane("XY").add(shape), palm_mags

# ---- build --------------------------------------------------------------------------
OBS = obstacles()
parts, info, plates, palms, PALM_MAGS = {}, {}, {}, {}, {}
for g in "LR":
    parts[g], info[g] = build_case(g, OBS)
    plates[g] = build_plate(g, info[g]["screws"])
    palms[g], PALM_MAGS[g] = build_palm(g)
    print(f"case {g}: posts {len(info[g]['posts'])}, plate screws {len(info[g]['screws'])}")

# ---- checks -------------------------------------------------------------------------
for g in "LR":
    for ref in USB_PORTS[g]:
        _, _, _, fx, fy, fa, _ = FPS[ref]
        assert poly_dist(to_board(fx, fy, fa, 0, 3.65), PCB[g]) < 0.3, f"{ref}: USB-C mouth is not at the board edge"
        assert inside(to_board(fx, fy, fa, 0, 0), PCB[g]), f"{ref}: USB-C body is not on its board"
def solid_ok(w, name):
    vals = w.solids().vals()
    assert len(vals) == 1, f"{name}: {len(vals)} solids"
    assert vals[0].isValid(), f"{name}: invalid solid"

for g in "LR":
    solid_ok(parts[g], f"case {g}"); solid_ok(palms[g], f"palm rest {g}"); solid_ok(plates[g], f"plate {g}")
    pcb_slab = prism(PCB[g], Z_PCB, Z_PCB + PCB_T)
    assert vol(parts[g].intersect(pcb_slab)) < 1e-3, f"case {g} hits the PCB"
    assert vol(parts[g].intersect(palms[g])) < 1e-3, f"palm rest {g} hits the case"
    assert vol(plates[g].intersect(parts[g])) < 1e-3, f"plate {g} hits the case"

# joined: the halves pushed together must not touch, JOIN_TOL apart on each side
join = geom.join_shift()
jr = parts["R"].union(plates["R"]).translate((join, 0, 0)); jl = parts["L"].union(plates["L"])
assert vol(jl.intersect(jr)) < 1e-3, "the joined halves overlap"
gap = jl.val().distance(jr.val())
wall_gap = nubs("R")[0][0] + join - nubs("L")[0][0]
assert abs(wall_gap - 2 * geom.JOIN_TOL) < 0.01 and gap > 0.25, f"gap between the joined halves {gap:.2f} mm"
for (x0, y0), (x1, y1) in zip(nubs("L"), nubs("R")):
    assert abs(y0 - y1) < 1e-6 and abs(x1 + join - x0 - wall_gap) < 0.01, "nubs do not face their recesses"
# the magnets pull the walls together: the nubs must still fit, and must stop any sideways slip
touch = parts["R"].translate((join - wall_gap, 0, 0))
assert vol(parts["L"].intersect(touch)) < 1e-2, "the nubs jam before the walls touch"
for d in ((0, 0.5, 0), (0, -0.5, 0), (0, 0, 0.5), (0, 0, -0.5)):
    assert vol(parts["L"].intersect(touch.translate(d))) > 0.5, f"nothing stops a slip by {d}"
for (p, _), (q, _) in zip(magnets("L"), magnets("R")):
    assert abs(p[1] - q[1]) < 1e-6 and abs(q[0] + join - p[0] - wall_gap) < 0.01, "magnets do not face each other"
assert vol(palms["L"].intersect(palms["R"].translate((join, 0, 0)))) < 1e-3, "the palm rests overlap when joined"

# ---- tent: each half turns about the line through its two outer corner magnets --
def outer_axis(g):
    """Model-space axis (start, end) through the outer back and outer front magnet, at z = 0,
    directed so a positive turn lifts the inner side."""
    pb, pf = dict(CORNERS[g])["outer back"], dict(CORNERS[g])["outer front"]
    a, b = cq.Vector(pb[0], -pb[1], 0), cq.Vector(pf[0], -pf[1], 0)
    ib = dict(CORNERS[g])["inner back"]
    probe = cq.Vector(ib[0], -ib[1], 0)
    turned = cq.Workplane("XY").add(cq.Vertex.makeVertex(*probe.toTuple())).rotate(a.toTuple(), b.toTuple(), 5).val()
    return (a, b) if turned.Z > 0 else (b, a)

def tilt(w, g, deg):
    a, b = outer_axis(g)
    return w.rotate(a.toTuple(), b.toTuple(), deg)

HALF = {g: parts[g].union(plates[g]).union(palms[g]) for g in "LR"}

def min_rect(w):
    """Smallest bounding rectangle of a part's footprint: (w, h, angle deg)."""
    vs, _ = w.val().tessellate(0.5, 0.5)
    pts = [(v.x, v.y) for v in vs]
    best = None
    for a in range(0, 180, 1):
        r = math.radians(a); c, s = math.cos(r), math.sin(r)
        us = [x * c + y * s for x, y in pts]; vv = [-x * s + y * c for x, y in pts]
        W, H = max(us) - min(us), max(vv) - min(vv)
        if best is None or W * H < best[0] * best[1]: best = (W, H, a)
    return best

fits = {}
for name, w in [("case_left", parts["L"]), ("case_right", parts["R"]), ("palm_rest_left", palms["L"]), ("palm_rest_right", palms["R"])]:
    W, H, a = min_rect(w)
    W, H = max(W, H), min(W, H)
    fits[name] = (W, H)
    assert W <= BED - 6 and H <= BED - 6, f"{name} {W:.0f} x {H:.0f} mm does not fit the {BED:g} mm bed"

# ---- export ---------------------------------------------------------------------------
# ezdxf and OCCT stamp the save/export time, random GUIDs and random UUIDs into
# the DXF and STEP headers, so two runs of an unchanged design differ in those
# bytes. Pin them: the geometry is what matters, and CI compares the committed
# files (make ci-case, .gitea/workflows/case.yml).
def normalize_dxf(path):
    txt = open(path).read()
    # $TDCREATE / $TDUPDATE: save time as a Julian float (group code 40)
    txt = re.sub(r"(\$TD(?:CREATE|UPDATE)\n 40\n)[0-9.eE+-]+", r"\g<1>0.0", txt)
    # $FINGERPRINTGUID / $VERSIONGUID: random GUIDs (group code 2 is "  2")
    for var in ("FINGERPRINTGUID", "VERSIONGUID"):
        txt = re.sub(r"(\$%s\n  2\n)\{[^}]*\}" % var,
                     r"\g<1>{00000000-0000-0000-0000-000000000000}", txt)
    # ezdxf also writes "<version> @ <save time>" into two DICTIONARYVAR
    # objects at the end of the file
    txt = re.sub(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?[+-]\d{2}:\d{2}",
                 "2026-01-01T00:00:00.000000+00:00", txt)
    # The CLASSES section lists the app classes the file uses; ezdxf writes
    # them in whatever order its internal set iterates in, which varies with
    # the process hash seed. The entries are self-contained and their order
    # carries no meaning, so sort them by class name.
    lines = txt.split("\n")
    # the section keyword follows its group code (  2), which follows SECTION
    i0 = next((i for i, ln in enumerate(lines)
               if ln == "CLASSES" and lines[i - 1] == "  2" and lines[i - 2] == "SECTION"), None)
    if i0 is not None:
        i1 = lines.index("ENDSEC", i0 + 1)
        assert lines[i1 - 1] == "  0", "ENDSEC not preceded by its group code"
        entries, cur = [], None
        for ln in lines[i0 + 1:i1 - 1]:  # the "  0" before ENDSEC belongs to ENDSEC
            if cur is not None and ln == "  0":
                entries.append(cur)
                cur = None
            if cur is None:
                cur = []
            cur.append(ln)
        if cur:
            entries.append(cur)
        entries.sort(key=lambda e: e[3] if len(e) > 3 else "")  # e = [  0, CLASS,  1, <name>, ...]
        out = []
        for e in entries:
            out.extend(e)
        lines[i0 + 1:i1 - 1] = out
        txt = "\n".join(lines)
    open(path, "w").write(txt)

def normalize_step(path):
    data = open(path, "rb").read()
    # FILE_NAME carries the export time
    data = re.sub(rb"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}", b"2026-01-01T00:00:00", data)
    # the assembly PRODUCT gets a random UUIDv1; pin every UUID in order of
    # first appearance to a fixed, unique value (the same UUID can appear
    # twice, e.g. id and name of one PRODUCT)
    seen = []
    def pin(m):
        u = m.group(0)
        if u not in seen:
            seen.append(u)
        i = seen.index(u)
        return ("{:08x}-0000-11f1-8000-{:012x}".format(i, i)).encode()
    data = re.sub(rb"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}",
                  pin, data)
    # NEXT_ASSEMBLY_USAGE_OCCURRENCE ids ('1', '3', ...) come from a counter
    # whose start varies per process; they are informational, renumber in order
    n = [0]
    def nauo(m):
        n[0] += 1
        return m.group(0).split(b"('")[0] + b"('" + str(n[0]).encode() + b"'"
    data = re.sub(rb"NEXT_ASSEMBLY_USAGE_OCCURRENCE\('[^']*'", nauo, data)
    open(path, "wb").write(data)

def flat(w):
    """Turn a part so its smallest bounding rectangle lies along X, at the origin."""
    W, H, a = min_rect(w)
    w2 = w.rotate((0, 0, 0), (0, 0, 1), -a)
    if H > W: w2 = w2.rotate((0, 0, 0), (0, 0, 1), 90)
    bb = w2.val().BoundingBox()
    return w2.translate((-bb.xmin, -bb.ymin, -bb.zmin))

names = {"L": "left", "R": "right"}
for g in "LR":
    cq.exporters.export(flat(parts[g]), os.path.join(args.out, f"case_{names[g]}.stl"), tolerance=0.05, angularTolerance=0.2)
    cq.exporters.export(flat(palms[g]), os.path.join(args.out, f"palm_rest_{names[g]}.stl"), tolerance=0.05, angularTolerance=0.2)
    # the plate's top face, moved down to z = 0 (section() would measure from the plate's own workplane)
    top = cq.Workplane("XY").add(plates[g].faces(">Z").val().translate(cq.Vector(0, 0, -Z_PLATE)))
    dxf = os.path.join(args.out, f"plate_{names[g]}.dxf")
    cq.exporters.export(top, dxf)
    normalize_dxf(dxf)
    txt = open(dxf).read()
    n_ent = sum(txt.count("\n" + k + "\n") for k in ("LINE", "ARC", "CIRCLE", "LWPOLYLINE", "SPLINE"))
    assert n_ent > 100, f"{dxf}: only {n_ent} entities"
    print(f"plate {names[g]}: {n_ent} DXF entities")
asm = cq.Assembly()
for g in "LR":
    sh = lambda w: w.translate((SHOW[g], 0, 0))
    # no colors here: with colors OCCT orders the presentation entities in its
    # color map by pointer, which varies per process (ASLR), so the exported
    # STEP is not reproducible. case_preview.png carries the colors.
    asm.add(sh(parts[g]), name=f"case_{names[g]}")
    asm.add(sh(plates[g]), name=f"plate_{names[g]}")
    asm.add(sh(palms[g]), name=f"palm_rest_{names[g]}")
    asm.add(sh(prism(PCB[g], Z_PCB, Z_PCB + PCB_T)), name=f"pcb_{names[g]}")
asm.export(os.path.join(args.out, "assembly.step"))
normalize_step(os.path.join(args.out, "assembly.step"))

# ---- tent wedges ----------------------------------------------------------------------
# In the case frame (case bottom at z = 0, flat), the desk of a half tented by t about
# its outer axis is the plane z = -(WEDGE_BASE + s tan t), s = plan distance from that
# axis towards the inner side. The wedge is an open frame between z = 0 and that plane:
# a column under every magnet, joined by walls that stay under the case and palm rest.
def wedge_frame(g, depth):
    c = dict(CORNERS[g]); (xo, yb), (xi, yf) = c["outer back"], c["inner front"]
    steps = [p[0] for p in on_board(g, geom.case_inner(g))]         # inner wall clear of every step
    xs = min(steps) - geom.CORNER_IN if g == "L" else max(steps) + geom.CORNER_IN
    walls = [((xo, yb), c["inner back"]), ((xo, yb), (xs, yb)), ((xo, yb), (xo, yf)), ((xo, yf), (xi, yf)),
             ((xo, yf), (xs, yf)), ((xs, yb), (xs, yf)), tuple(PALM_MAGS[g])] + [((x, yf), (x, y)) for x, y in PALM_MAGS[g]]
    h = WEDGE_WALL / 2
    out = None
    for (x0, y0), (x1, y1) in walls:
        w = prism(rect(min(x0, x1) - h, min(y0, y1) - h, max(x0, x1) + h, max(y0, y1) + h), -depth, 0)
        out = w if out is None else out.union(w)
    for p in list(c.values()) + PALM_MAGS[g]: out = out.union(cyl(p, WEDGE_COL, -depth, 0))
    # stay under the parts, WEDGE_IN inside their edges
    ring = PALM_MAGS[g]; px = [p[0] for p in ring]; py = ring[0][1]
    foot = (cq.Workplane("XY").workplane(offset=-depth).polyline([C(p) for p in CASE[g]]).close()
            .offset2D(-WEDGE_IN, "intersection").extrude(depth))
    m = 12 - WEDGE_IN
    foot = foot.union(prism(rect(min(px) - m, yf - 4, max(px) + m, py + m), -depth, 0))
    return out.intersect(foot)

def build_wedge(g, deg, mark):
    """Wedge in the case frame, and its height under each magnet."""
    pb, pf, ib = (C(dict(CORNERS[g])[k]) for k in ("outer back", "outer front", "inner back"))
    assert abs(pb[0] - pf[0]) < 1e-6
    t, side = math.radians(deg), math.copysign(1, ib[0] - pb[0])
    high = lambda p: WEDGE_BASE + side * (p[0] - pb[0]) * math.tan(t)
    w = wedge_frame(g, 90)
    N = cq.Vector(side * math.sin(t), 0, math.cos(t))
    desk = cq.Plane(origin=(pb[0], pb[1], -WEDGE_BASE), xDir=(0, 1, 0), normal=N.toTuple())
    w = w.intersect(cq.Workplane(desk).rect(4000, 4000).extrude(1000))
    spots = CORNERS[g] + [(f"palm rest {n + 1}", p) for n, p in
                          enumerate(sorted(PALM_MAGS[g], key=lambda p: abs(p[0] - pb[0])))]
    for name, p in spots:
        under = cyl(p, MAGNET[0] / 2, -MAGNET[1] - 0.8, 0)
        assert vol(w.intersect(under)) > 0.999 * vol(under), f"wedge {g} {deg}: magnet {name} not in solid"
        w = w.cut(cyl(p, MAGNET[0] / 2, -MAGNET[1], 1))
    for p in PINS[g]: w = w.union(cyl(p, WEDGE_PIN[0] / 2, -0.5, WEDGE_PIN[1]).faces(">Z").chamfer(0.4))
    for i in range(mark):                          # dots on the back wall: 1 = smallest angle
        w = w.cut(cyl((pb[0] + side * (20 + 5 * i), -pb[1]), 1.0, -0.8, 1))
    return w, [(name, high(p)) for name, p in spots]

ANGLES = sorted(set(args.tent))
assert ANGLES and 0 < ANGLES[0] and ANGLES[-1] <= 15, "tent angles must be between 0 and 15 deg"
WEDGES = {}                                 # (g, deg) -> (wedge in the case frame, heights)
for i, deg in enumerate(ANGLES):
    for g in "LR":
        w, heights = WEDGES[g, deg] = build_wedge(g, deg, i + 1)
        solid_ok(w, f"wedge {g} {deg}")
        assert vol(w.intersect(parts[g])) < 1e-3 and vol(w.intersect(palms[g])) < 1e-3, f"wedge {g} {deg} hits the case"
        for ref in ("SW89", "SW90") if g == "R" else ():
            assert vol(w.intersect(cyl(info[g][ref], BOOT_HOLE / 2, -90, 0))) < 1e-3, f"wedge {deg} covers the hole of {ref}"
        up = tilt(w, g, deg); bb = up.val().BoundingBox()
        desk = -WEDGE_BASE * math.cos(math.radians(deg))
        assert abs(bb.zmin - desk) < 0.02, (g, deg, bb.zmin, desk)
        zcase = tilt(HALF[g], g, deg).val().BoundingBox().zmin
        assert zcase > desk + 1.0, f"case {g} at {deg} deg reaches {zcase - desk:.1f} mm from the desk"
        assert max(bb.xlen, bb.ylen) <= BED - 6, f"wedge {g} {deg}: {bb.xlen:.0f} x {bb.ylen:.0f} mm does not fit the bed"

def deg_s(d): return f"{d:g}".replace(".", "_")
with open(os.path.join(args.out, "tent_wedges.csv"), "w", newline="") as f:
    out = csv.writer(f)
    out.writerow(["tent_deg", "half", "dots", "size_x_mm", "size_y_mm", "size_z_mm"] + [f"{n} mm" for n, _ in WEDGES["L", ANGLES[0]][1]])
    for i, deg in enumerate(ANGLES):
        for g in "LR":
            w, heights = WEDGES[g, deg]
            up = tilt(w, g, deg); bb = up.val().BoundingBox()
            out.writerow([f"{deg:g}", names[g], i + 1] + [f"{v:.1f}" for v in (bb.xlen, bb.ylen, bb.zlen)] + [f"{h:.1f}" for _, h in heights])
            cq.exporters.export(up.translate((-bb.xmin, -bb.ymin, -bb.zmin)),
                                os.path.join(args.out, f"tent_wedge_{names[g]}_{deg_s(deg)}deg.stl"), tolerance=0.05, angularTolerance=0.2)
            print(f"tent wedge {names[g]} {deg:g} deg: {bb.xlen:.0f} x {bb.ylen:.0f} x {bb.zlen:.0f} mm, {vol(w) / 1000:.0f} cm3")

# ---- preview -------------------------------------------------------------------------
try:
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    fig = plt.figure(figsize=(16, 16), facecolor="#1e1f22")
    gs = fig.add_gridspec(2, 1, height_ratios=[1.0, 1.0])
    ax = fig.add_subplot(gs[0, :]); ax.set_facecolor("#1e1f22"); ax.set_aspect("equal"); ax.axis("off")
    dx = 0.0                                  # SHOW offset of the half being drawn
    def CS(p): return (p[0] + dx, -p[1])
    def draw_poly(poly, **kw): ax.fill([p[0] + dx for p in poly], [-p[1] for p in poly], **kw)
    def draw_edges(a, w, col, lw=0.8, flip=False):
        for e in w.edges().vals():
            pts = [e.positionAt(i / 16).toTuple() for i in range(17)]
            a.plot([p[0] + dx for p in pts], [-p[1] if flip else p[1] for p in pts], color=col, lw=lw)
    for g in "LR":
        dx = SHOW[g]
        draw_poly(PCB[g], fc="#1f5135", ec="#58b07a", lw=1)
        for k in keys:
            if k["half"] != g: continue
            draw_poly([key_point(k, x, y) for x, y in rect(-7, -7, 7, 7)], fc="none", ec="#8fa3b8", lw=0.6)
        draw_edges(ax, parts[g].section(Z_WALL - 0.5), "#d0d2cd")
        draw_edges(ax, palms[g].section(1.0), "#c7a27a")
        for p in info[g]["posts"]: ax.add_patch(plt.Circle(CS(p), POST_R, color="#e0c060"))
        for p in info[g]["screws"]: ax.add_patch(plt.Circle(CS(p), 1.6, color="#6fb3ff"))
        for p in nubs(g): ax.add_patch(plt.Circle(CS(p), 2, color="#ffe45c"))
        for p, d_ in magnets(g): ax.add_patch(plt.Circle(CS((p[0] + d_, p[1])), 2.5, color="#e6e9ee"))
        for name, p in CORNERS[g]: ax.add_patch(plt.Circle(CS(p), 3.1, color="#ff7a5c"))
        for p in PALM_MAGS[g]: ax.add_patch(plt.Circle(CS(p), 3.1, color="#ff7a5c"))
        for p in info[g]["m3"]: ax.add_patch(plt.Circle(CS(p), 2, color="#b07aff"))
    dx = SHOW["R"]
    for ref in ("SW89", "SW90"): ax.add_patch(plt.Circle(CS(info["R"][ref]), 2.5, color="#ff5cc8"))
    for g in "LR":
        dx = SHOW[g]
        for p in info[g]["usb"]: ax.add_patch(plt.Circle(CS(p), 3, color="#5cffd0"))
        a_, b_ = [dict(CORNERS[g])[k] for k in ("outer back", "outer front")]
        ax.plot([a_[0] + dx, b_[0] + dx], [-a_[1], -b_[1]], color="#ffffff", lw=0.8, ls="--")
    ax.set_title("Top view: walls (grey), PCB (green), PCB posts (yellow), plate screws (blue), tenting magnets (orange), "
                 "palm rest M3 (purple),\njoining magnets (white) and nubs (yellow, on the split), BOOTSEL/RESET holes (pink), USB-C ports (cyan), tent axis per half (dashed); "
                 f"right half drawn {SHOW_GAP:g} mm further right",
                 color="#d0d2cd", fontsize=9)
    ax.autoscale_view()
    ax3 = fig.add_subplot(gs[1, :], projection="3d"); ax3.set_facecolor("#1e1f22"); ax3.axis("off")
    for g in "LR":
        for w, col in [(parts[g], "#5d6670"), (plates[g], "#b8bcc2"), (palms[g], "#7a6a5c")] + \
                      [(WEDGES[g, ANGLES[-1]][0], "#ff7a5c")]:
            vs, tris = tilt(w, g, ANGLES[-1]).translate((SHOW[g], 0, 0)).val().tessellate(0.8, 1.0)
            V = [v.toTuple() for v in vs]
            ax3.add_collection3d(Poly3DCollection([[V[i] for i in tri] for tri in tris], facecolor=col, edgecolor="none"))
    allv = [v for g in "LR" for v in HALF[g].translate((SHOW[g], 0, 0)).val().tessellate(2.0)[0]]
    xs = [v.x for v in allv]; ys2 = [v.y for v in allv]
    cx, cy, r = (min(xs) + max(xs)) / 2, (min(ys2) + max(ys2)) / 2, (max(xs) - min(xs)) / 2
    ax3.set_xlim(cx - r, cx + r); ax3.set_ylim(cy - r, cy + r); ax3.set_zlim(-r / 2, r / 2)
    ax3.set_ylim(cy - r * 0.55, cy + r * 0.55); ax3.set_box_aspect((1, 0.55, 0.3), zoom=1.0); ax3.view_init(elev=26, azim=-64)
    ax3.set_title(f"Both halves at a {ANGLES[-1]:g} deg tent on their magnetic wedges (orange)", color="#d0d2cd", fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(args.out, "case_preview.png"), dpi=110, facecolor=fig.get_facecolor())
except ImportError:
    print("matplotlib not installed: no preview")

print("USB-C slots:", ", ".join(f"{names[g]} {' '.join(USB_PORTS[g])}" for g in "LR"))
for name, (W, H) in fits.items(): print(f"{name}: {W:.0f} x {H:.0f} mm")
