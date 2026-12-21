# Copyright 2026 Evaggelos Balaskas
# SPDX-License-Identifier: GPL-2.0-or-later
"""Generate the KiCad board (switches, diodes, LEDs), keys_kicad.csv and kicad_preview.png.

Usage: python3 gen_kicad.py [--out DIR]   (default: current directory)
"""
import argparse, math, csv, os, re
import geom
import kicad_mod
ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
ap.add_argument("--out", default=".", help="output directory (default: current directory)")
OUTDIR = ap.parse_args().out
os.makedirs(OUTDIR, exist_ok=True)
def outp(name): return os.path.join(OUTDIR, name)
K = geom.K
P = 19.05
# centre the board on an A2 sheet (594 x 420 mm); KiCad y axis points down, like ours
xs=[k["gx"] for k in K]; ys=[k["gy"] for k in K]
ox = 297 - (min(xs)+max(xs))/2
oy = 210 - (min(ys)+max(ys))/2
for k in K:
    k["kx"] = round(k["gx"]+ox,3); k["ky"] = round(k["gy"]+oy,3); k["ka"] = round(-k["a"],3) + 0.0
# stable reference numbering: left half then right half, in key order
n = 0
for g in "LR":
    for k in K:
        if k["g"]==g:
            n += 1; k["ref"] = f"SW{n}"

# ---- key matrix and LED matrix, one per half (the halves share only I2C).
# Rows are the physical rows. Columns follow the number row of the half; keys in
# shorter rows go to the nearest column, keeping their left-to-right order.
# Left: 6 x 7 on an MCP23017. Right: 6 x 9 on the RP2040.
# LEDs: IS31FL3733 per half, anode -> SW(row + 1), cathode -> CS(led_cs(half, col)).
ROW_OF_Y = {0: 0, 1.5: 1, 2.5: 2, 3.5: 3, 4.5: 4, 5.5: 5}

def fit_columns(xs, refs):
    """Assign sorted xs to strictly increasing column indices, least total distance."""
    n, m = len(xs), len(refs)
    INF = float("inf")
    best = [[INF]*(m+1) for _ in range(n+1)]; best[0] = [0.0]*(m+1)
    for i in range(1, n+1):
        for j in range(i, m+1):
            best[i][j] = min(best[i][j-1], best[i-1][j-1] + abs(xs[i-1] - refs[j-1]))
    cols, j = [], m
    for i in range(n, 0, -1):
        while best[i][j] == best[i][j-1]: j -= 1
        cols.append(j-1); j -= 1
    return cols[::-1]

MATRIX = {}
# IS31FL3733 CS output of each matrix column. The chip has 16 and needs 7 or 9, so the
# columns use (mostly) every other pin: 0.8 mm between the lines instead of 0.4 leaves
# room for their vias. Right to left along the bottom side of the chip (seen from the
# front), then up its left side, so that the lines leave in the order of the columns.
LED_CS = {"L": [14, 12, 10, 8, 6, 3, 1], "R": [16, 14, 13, 12, 10, 8, 6, 3, 1]}
def led_cs(g, col):
    """IS31FL3733 CS output (1-16) of matrix column col in half g."""
    return LED_CS[g][col]
for g in "LR":
    half = [k for k in K if k["g"] == g]
    refs = sorted(k["x"] + k["w"]/2 for k in half if k["y"] == 1.5)
    for y, r in ROW_OF_Y.items():
        row = sorted((k for k in half if k["y"] == y), key=lambda k: k["x"])
        for k, c in zip(row, fit_columns([k["x"] + k["w"]/2 for k in row], refs)):
            k["row"], k["col"] = r, c
    MATRIX[g] = (len(ROW_OF_Y), len(refs))
    cells = [(k["row"], k["col"]) for k in half]
    assert len(cells) == len(set(cells)), f"matrix clash in half {g}"
    assert len(refs) <= 16 and len(ROW_OF_Y) <= 12, "IS31FL3733 is 12 SW x 16 CS"
    cs = [led_cs(g, c) for c in range(len(refs))]
    assert len(set(cs)) == len(cs) and all(1 <= n <= 16 for n in cs), f"CS outputs of half {g}: {cs}"

with open(outp("keys_kicad.csv"),"w",newline="") as f:
    w = csv.writer(f); w.writerow(["ref","label","half","width_u","x_mm","y_mm","kicad_angle_deg","row","col","led_sw","led_cs"])
    for k in sorted(K,key=lambda k:int(k["ref"][2:])):
        w.writerow([k["ref"],k["l"],k["g"],k["w"],k["kx"],k["ky"],k["ka"],k["row"],k["col"],k["row"]+1,led_cs(k["g"],k["col"])])

# ---- footprint geometry, front view, mm, relative to the switch centre (y down).
# Cherry MX switch on a Kailh CPG151101S11 hot-swap socket (socket on the back).
# Switch orientation is the Cherry datasheet one: pins north, LED window south.
# Set SWITCH_FLIP = True to turn every switch 180 deg (pins south, LED north).
SWITCH_FLIP = False
MX_HOLES = [(0.0, 0.0, 4.0),            # centre post
            (-5.08, 0.0, 1.75),         # PCB-mount pegs (unused by plate-mount switches)
            (5.08, 0.0, 1.75),
            (-3.81, -2.54, 3.0),        # switch pins enter the socket here
            (2.54, -5.08, 3.0)]
SOCKET_PADS = [("1", -7.085, -2.54),    # Kailh socket solder tabs, on B.Cu
               ("2", 5.842, -5.08)]
SOCKET_PAD_SIZE = (2.55, 2.5)
# Cherry stabiliser: wire spacing per key width, small hole north, large hole south
def stab_dx(w):
    if w < 2: return None
    return 11.938 if w < 3 else 19.05     # 2U-2.75U share 23.876 mm; 3U is 38.1 mm
STAB_HOLES = [(-6.985, 3.05), (8.255, 4.0)]
# Per-key backlight: Lite-On LTW-C230DS (white, 1206 reverse mount: body 3.2 x 1.6,
# lens 1.5 x 1.6 standing 1.1 mm into the board) on the back, shining up through a
# cutout under the switch LED window (Cherry LED position 0, +5.08). Driven by the
# IS31FL3733 matrix. Datasheet DS22-2007-0232 rev B, "Suggest Soldering Pad
# Dimensions": two 1.5 x 1.6 pads, 5.1 overall, with a 2.1 x 2.3 cutout between
# them. The pads there touch the cutout; here their inner edge stays LED_EDGE_GAP
# from it (JLCPCB copper-to-routed-edge minimum), so they cover 0.25 of each 0.5 mm
# terminal and keep the outer 5.1 mm.
LED_AT = (0.0, 5.08)
LED_HOLE = (2.1, 2.3)                   # Edge.Cuts cutout, along x / along y
LED_HOLE_R = 0.5                        # corner radius (the mill rounds them anyway)
LED_EDGE_GAP = 0.3
_led_in, _led_out = LED_HOLE[0] / 2 + LED_EDGE_GAP, 5.1 / 2
LED_PAD_SIZE = (round(_led_out - _led_in, 3), 1.6)
LED_PADS = [("1", -round((_led_in + _led_out) / 2, 3)), ("2", round((_led_in + _led_out) / 2, 3))]  # 1 = K, 2 = A
# Matrix diode 1N4148W (SOD-123) on the back, south of the LED.
# COL2ROW: column -> switch pad 1, switch pad 2 -> diode A, diode K -> row.
DIODE_AT = (0.0, 7.4)
# PCB-mount (screw-in) stabilisers: free radius on the back round each hole, for the
# screw head and washer (small hole) and the housing clips (large hole)
STAB_KEEP = {3.05: 3.0, 4.0: 2.6}
DIODE_SIDE = 3.0              # keys above a step of the inner edge: diode moved this far from the step
DIODE_PADS = [("1", -1.65), ("2", 1.65)]  # 1 = K, 2 = A
DIODE_PAD_SIZE = (0.9, 1.2)

OUTLINE = {g: [(x + ox, y + oy) for x, y in geom.to_drawing(g, geom.pcb_outline(g))] for g in "LR"}

def seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)

def edge_dist(p, poly):
    """Distance from p to the edge of a simple polygon, negative outside it."""
    inside = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > p[1]) != (y2 > p[1]) and p[0] < x1 + (p[1] - y1) * (x2 - x1) / (y2 - y1): inside = not inside
    d = min(seg_dist(p, a, b) for a, b in zip(poly, poly[1:] + poly[:1]))
    return d if inside else -d

def inside_outline(court, g, margin):
    """Convex polygon court at least margin inside the board outline of half g."""
    o = OUTLINE[g]
    if any(edge_dist(p, o) < margin for p in court): return False
    # an outline corner (corner cut-off, step) may poke into the side of court
    def away(p): return -edge_dist(p, court) >= margin
    return all(away(p) for p in o)

def diode_at(k):
    """Diode position in the switch frame: moved sideways where a step of the inner
    board edge runs just in front of the key."""
    for dx in (0.0, -DIODE_SIDE, DIODE_SIDE):
        pts = [place(k, (DIODE_AT[0] + dx + sx * 2.1, DIODE_AT[1] + sy * 0.6)) for sx in (-1, 1) for sy in (-1, 1)]
        if all(edge_dist(p, OUTLINE[k["g"]]) >= 0.5 for p in pts): return (DIODE_AT[0] + dx, DIODE_AT[1])
    raise AssertionError(f"no room for the diode of {k['ref']}")

def qs(text):
    """KiCad s-expression string: escape backslash and double quote."""
    return '"' + str(text).replace("\\", "\\\\").replace('"', '\\"') + '"'

def sw_xy(x, y):
    return (-x, -y) if SWITCH_FLIP else (x, y)

def holes(k):
    """All NPTH holes of a key as (x, y, drill)."""
    out = [(*sw_xy(x, y), d) for x, y, d in MX_HOLES]
    dx = stab_dx(k["w"])
    if dx:
        out += [(sx, y, d) for sx in (-dx, dx) for y, d in STAB_HOLES]
        for x, y, d in out[len(MX_HOLES):]:                          # room for the screw head on the board
            assert edge_dist(place(k, sw_xy(x, y)), OUTLINE[k["g"]]) >= STAB_KEEP[d], f"stabiliser hole of {k['ref']} too near the edge"
    return out

def ref_at(k):
    """Reference text above the switch; lower where a step of the board edge is in the way."""
    return "0 -8" if all(edge_dist(place(k, (x, -8.6)), OUTLINE[k["g"]]) > 0.2 for x in (-2.5, 2.5)) else "-4.5 -6"

def fp(k):
    w = k["w"]*P; a = k["ka"]   # pad and text angles in a .kicad_pcb file are absolute
    s = [f'  (footprint "ErgoTKL:SW_MX_Hotswap_Kailh_{k["w"]:g}u" (layer "F.Cu") (at {k["kx"]} {k["ky"]} {a})',
         f'    (fp_text reference "{k["ref"]}" (at {ref_at(k)} {a}) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
         f'    (fp_text value {qs(k["l"])} (at 0 8 {a}) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))',
         f'    (fp_rect (start {-w/2:.3f} {-P/2:.3f}) (end {w/2:.3f} {P/2:.3f}) (stroke (width 0.1) (type solid)) (fill none) (layer "Dwgs.User"))',
         '    (fp_rect (start -7 -7) (end 7 7) (stroke (width 0.15) (type solid)) (fill none) (layer "Eco1.User"))']
    for x, y, d in holes(k):
        s.append(f'    (pad "" np_thru_hole circle (at {x:g} {y:g} {a}) (size {d:g} {d:g}) (drill {d:g}) (layers "*.Cu" "*.Mask"))')
    pw, ph = SOCKET_PAD_SIZE
    for name, x, y in SOCKET_PADS:
        x, y = sw_xy(x, y)
        net = net_sx(k["sw_nets"][name])
        s.append(f'    (pad "{name}" smd rect (at {x:g} {y:g} {a}) (size {pw:g} {ph:g}) (layers "B.Cu" "B.Paste" "B.Mask"){net})')
    s.append('  )')
    return "\n".join(s)

def place(k, local):
    """Board position of a point given in the switch frame (front view)."""
    x, y = sw_xy(*local); r = math.radians(k["a"])
    return (round(k["kx"] + x*math.cos(r) - y*math.sin(r), 3), round(k["ky"] + x*math.sin(r) + y*math.cos(r), 3))

def back_fp(k, lib, ref, value, at, pads, pad_size, nets, extra=()):
    """Two-pad SMD footprint on the back. Pad coordinates are front view, so they
    line up with the switch frame; pin 1 is the cathode."""
    x0, y0 = place(k, at); a = k["ka"]
    if SWITCH_FLIP: a = round(a + 180, 3)
    pw, ph = pad_size
    s = [f'  (footprint "{lib}" (layer "B.Cu") (at {x0} {y0} {a})',
         f'    (fp_text reference "{ref}" (at 0 0 {a}) (layer "B.Fab") (effects (font (size 0.6 0.6) (thickness 0.1)) (justify mirror)))',
         f'    (fp_text value {qs(value)} (at 0 1.6 {a}) (layer "B.Fab") hide (effects (font (size 0.6 0.6) (thickness 0.1)) (justify mirror)))']
    kx = pads[0][1] - pad_size[0]/2 - 0.3     # cathode mark just outside pad 1
    s.append(f'    (fp_line (start {kx:g} {-ph/2:g}) (end {kx:g} {ph/2:g}) (stroke (width 0.15) (type solid)) (layer "B.SilkS"))')
    s += [e.format(a=a) for e in extra]
    for name, px in pads:
        net = net_sx(nets.get(name))
        s.append(f'    (pad "{name}" smd rect (at {px:g} 0 {a}) (size {pw:g} {ph:g}) (layers "B.Cu" "B.Paste" "B.Mask"){net})')
    s.append('  )')
    return "\n".join(s)

def diode_fp(k):
    return back_fp(k, "ErgoTKL:D_SOD-123", "D" + k["ref"][2:], "1N4148W", diode_at(k), DIODE_PADS, DIODE_PAD_SIZE,
                   k["d_nets"])

def led_cutout():
    """Rounded-rectangle light cutout on Edge.Cuts, footprint-local coordinates."""
    w, h = LED_HOLE[0] / 2, LED_HOLE[1] / 2; r = LED_HOLE_R; c = r * (1 - math.sqrt(0.5))
    st = '(stroke (width 0.05) (type solid)) (layer "Edge.Cuts"))'
    out = [f'    (fp_line (start {-w + r:g} {-h:g}) (end {w - r:g} {-h:g}) {st}',
           f'    (fp_line (start {w:g} {-h + r:g}) (end {w:g} {h - r:g}) {st}',
           f'    (fp_line (start {w - r:g} {h:g}) (end {-w + r:g} {h:g}) {st}',
           f'    (fp_line (start {-w:g} {h - r:g}) (end {-w:g} {-h + r:g}) {st}']
    for sx, sy in ((1, -1), (1, 1), (-1, 1), (-1, -1)):
        a0 = (sx * (w - r), sy * h) if sx * sy < 0 else (sx * w, sy * (h - r))
        a1 = (sx * w, sy * (h - r)) if sx * sy < 0 else (sx * (w - r), sy * h)
        mid = (sx * (w - c), sy * (h - c))
        out.append(f'    (fp_arc (start {a0[0]:g} {a0[1]:g}) (mid {mid[0]:.4f} {mid[1]:.4f}) (end {a1[0]:g} {a1[1]:g}) {st}')
    return out

def led_fp(k):
    return back_fp(k, "ErgoTKL:LED_1206_ReverseMount", "LED" + k["ref"][2:], "LTW-C230DS", LED_AT, LED_PADS,
                   LED_PAD_SIZE, k["led_nets"], extra=led_cutout())

# ---- nets. COL2ROW: column -> switch pad 1, switch pad 2 -> diode A, diode K -> row.
NETS = {}
def net_id(name): return NETS.setdefault(name, len(NETS) + 1)
def net_sx(name): return f' (net {net_id(name)} "{name}")' if name else ""
for g in "LR":
    for r in range(MATRIX[g][0]): net_id(f"{g}_ROW{r}")
    for c in range(MATRIX[g][1]): net_id(f"{g}_COL{c}")
    for r in range(MATRIX[g][0]): net_id(f"{g}_LED_SW{r+1}")
    for c in range(MATRIX[g][1]): net_id(f"{g}_LED_CS{led_cs(g, c)}")
for k in sorted(K, key=lambda k: int(k["ref"][2:])):
    n, g = int(k["ref"][2:]), k["g"]
    k["sw_nets"] = {"1": f"{g}_COL{k['col']}", "2": f"Net-(D{n}-A)"}
    k["d_nets"] = {"1": f"{g}_ROW{k['row']}", "2": f"Net-(D{n}-A)"}
    k["led_nets"] = {"1": f"{g}_LED_CS{led_cs(g, k['col'])}", "2": f"{g}_LED_SW{k['row']+1}"}
    net_id(f"Net-(D{n}-A)")

# ---- ICs, all on the back, in the free strip between the F-row and the number row
# (strip centre y = 1.25 U in each half's layout grid, about 12 mm high).
# Position: (half, x_U, y_U, extra rotation in deg clockwise).
LIBDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib", "footprints")
QFN56 = kicad_mod.load(os.path.join(LIBDIR, "QFN-56-1EP_7x7mm_P0.4mm_EP3.2x3.2mm.kicad_mod"))
QFN48 = kicad_mod.load(os.path.join(LIBDIR, "QFN-48-1EP_6x6mm_P0.4mm_EP4.2x4.2mm.kicad_mod"))
SSOP28 = kicad_mod.load(os.path.join(LIBDIR, "SSOP-28_5.3x10.2mm_P0.65mm.kicad_mod"))

# RP2040 (MCU_RaspberryPi:RP2040). GPIO pins: 0-7 -> 2-9, 8-15 -> 11-18, 16-21 -> 27-32, 22-29 -> 34-41
RP_GPIO_PIN = {g: (2 + g if g < 8 else 3 + g if g < 16 else 11 + g if g < 22 else 12 + g) for g in range(30)}
# Key matrix on every other pin, for the same reason as LED_CS: rows up the left side of
# the chip (seen from the front), columns along the bottom and up the right side. The
# firmware has the same lists (matrix.c); smoke_test.py compares them.
ROW_GPIO = [29, 27, 25, 23, 21, 19]
COL_GPIO = [18, 16, 14, 12, 10, 8, 6, 4, 2]
RP2040_GPIO = {0: "I2C_SDA", 1: "I2C_SCL"}                          # I2C0 on GP0/GP1
RP2040_GPIO.update({p: f"R_ROW{r}" for r, p in enumerate(ROW_GPIO)})
RP2040_GPIO.update({p: f"R_COL{c}" for c, p in enumerate(COL_GPIO)})
assert len(ROW_GPIO) == MATRIX["R"][0] and len(COL_GPIO) == MATRIX["R"][1] and len(RP2040_GPIO) == 17
rp = {str(RP_GPIO_PIN[g]): n for g, n in RP2040_GPIO.items()}
rp.update({p: "+3V3" for p in ("1", "10", "22", "33", "42", "49", "43", "44", "48")})  # IOVDD, ADC_AVDD, VREG_VIN, USB_VDD
rp.update({"23": "+1V1", "50": "+1V1", "45": "+1V1"})                 # DVDD, VREG_VOUT
rp.update({"19": "GND", "57": "GND", "20": "XIN", "21": "XOUT", "24": "SWCLK", "25": "SWDIO", "26": "RUN",
           "46": "USB_DM", "47": "USB_DP", "51": "QSPI_SD3", "52": "QSPI_SCLK", "53": "QSPI_SD0",
           "54": "QSPI_SD2", "55": "QSPI_SD1", "56": "QSPI_SS"})

# MCP23017-x/SS (Interface_Expansion:MCP23017x-x-SO pinout). Columns are inputs with the
# internal pull-ups (GPA0-6), rows are driven low (GPB0-5). GPA7/GPB7 are left free:
# on current silicon they are output-only. Address 0x20 (A2-A0 = GND).
mcp = {str(21 + c): f"L_COL{c}" for c in range(MATRIX["L"][1])}
mcp.update({str(1 + r): f"L_ROW{r}" for r in range(MATRIX["L"][0])})
mcp.update({"9": "+3V3", "10": "GND", "12": "I2C_SCL", "13": "I2C_SDA", "15": "GND", "16": "GND", "17": "GND",
            "18": "+3V3"})                                                 # INTA (20) unused

# IS31FL3733-QF (Driver_LED:IS31FL3733-QF pinout; supplies per the Lumissil datasheet rev. G):
# PVCC/AVCC/DVCC on +5V, VIO on +3V3, SYNC and INTB floating, IICRST to GND, SDB to +3V3,
# R_EXT to a 20k resistor. Address 0x50 + 4*ADDR2 + ADDR1: left GND/GND = 0x50, right GND/SCL = 0x51.
IS_SW_PIN = [2, 3, 4, 6, 7, 8, 9, 10, 11, 13, 14, 15]
IS_CS_PIN = [16, 17, 18, 19, 21, 22, 23, 24, 25, 26, 27, 28, 30, 31, 32, 33]
def is31(g, addr1):
    m = {str(IS_SW_PIN[r]): f"{g}_LED_SW{r+1}" for r in range(MATRIX[g][0])}
    m.update({str(IS_CS_PIN[led_cs(g, c) - 1]): f"{g}_LED_CS{led_cs(g, c)}" for c in range(MATRIX[g][1])})
    m.update({p: "GND" for p in ("5", "12", "34", "48", "49", "47")})        # PGND, AGND, GND, EP, IICRST
    m.update({p: "+5V" for p in ("20", "29", "37", "38")})                  # PVCC, AVCC, DVCC
    m.update({"39": "+3V3", "46": "+3V3", "41": "I2C_SDA", "42": "I2C_SCL",
              "35": f"{g}_DRV_REXT", "43": addr1, "44": "GND"})
    return m

ICS = [  # ref, footprint, lib id, value, half, x_U, y_U, extra rotation, pin -> net
    ("U1", QFN56, "Package_DFN_QFN:QFN-56-1EP_7x7mm_P0.4mm_EP3.2x3.2mm", "RP2040", "R", 8.0, 1.25, 0, rp),
    ("U2", SSOP28, "Package_SO:SSOP-28_5.3x10.2mm_P0.65mm", "MCP23017-E/SS", "L", 3.4, 1.25, 90, mcp),
    ("U3", QFN48, "Package_DFN_QFN:QFN-48-1EP_6x6mm_P0.4mm_EP4.2x4.2mm", "IS31FL3733-QFLS4", "L", 1.0, 1.25, 0, is31("L", "GND")),
    ("U4", QFN48, "Package_DFN_QFN:QFN-48-1EP_6x6mm_P0.4mm_EP4.2x4.2mm", "IS31FL3733-QFLS4", "R", 12.5, 1.25, 0, is31("R", "I2C_SCL")),
]
# Chips and their support parts square to the board (0/90 deg) instead of at their
# half's key angle (about 17 deg): the autorouter lays tracks at 45/90 deg and could
# not leave the pins of a 0.4 mm-pitch QFN turned 17 deg without clipping the next pin.
# Switches, LEDs and diodes keep the key angle; edge connectors keep their edge's.
SQUARE_PARTS = True
THERMAL_VIA = (0.6, 0.3)      # vias in each exposed pad, to the In1.Cu GND plane and the GND pours

def thermal_vias(fpd):
    """Copy of a QFN footprint with a 3 x 3 grid of vias in its exposed pad (named like
    the pad, so they share its net), as in KiCad's *_ThermalVias footprints."""
    ep = max((p for p in fpd["pads"] if any(l.endswith(".Cu") for l in p["layers"])), key=lambda p: p["w"] * p["h"])
    if min(ep["w"], ep["h"]) < 2:      # no exposed pad (SSOP and the like)
        return fpd
    pitch = min(1.2, (min(ep["w"], ep["h"]) - THERMAL_VIA[0] - 0.4) / 2)
    vias = [dict(name=ep["name"], type="thru_hole", shape="circle", x=ep["x"] + i * pitch, y=ep["y"] + j * pitch,
                 angle=0.0, w=THERMAL_VIA[0], h=THERMAL_VIA[0], layers=["*.Cu"], rratio=None,
                 drill=("circle", THERMAL_VIA[1], THERMAL_VIA[1]))
            for i in (-1, 0, 1) for j in (-1, 0, 1)]
    return dict(fpd, pads=fpd["pads"] + vias)

IC_PLACED = []
for ref, fpd, lib, value, g, xu, yu, rot, pins in ICS:
    fpd = thermal_vias(fpd)
    gx, gy, a = geom.place(g, xu, yu)
    fx, fy, ka = gx + ox, gy + oy, round(-((0 if SQUARE_PARTS else a) + rot), 3)
    for n in pins.values(): net_id(n)
    IC_PLACED.append(dict(ref=ref, g=g, fp=fpd, lib=lib, value=value, fx=fx, fy=fy, ka=ka, pins=pins,
                          court=kicad_mod.courtyard_board(fpd, fx, fy, ka)))

hdr = '''(kicad_pcb (version 20221018) (generator "claude")
  (general (thickness 1.6))
  (paper "A2")
  (layers
    (0 "F.Cu" signal) (1 "In1.Cu" power "In1.GND") (2 "In2.Cu" signal) (31 "B.Cu" signal)
    (32 "B.Adhes" user "B.Adhesive") (33 "F.Adhes" user "F.Adhesive")
    (34 "B.Paste" user) (35 "F.Paste" user)
    (36 "B.SilkS" user "B.Silkscreen") (37 "F.SilkS" user "F.Silkscreen")
    (38 "B.Mask" user) (39 "F.Mask" user)
    (40 "Dwgs.User" user "User.Drawings") (41 "Cmts.User" user "User.Comments")
    (42 "Eco1.User" user "User.Eco1") (43 "Eco2.User" user "User.Eco2")
    (44 "Edge.Cuts" user) (45 "Margin" user)
    (46 "B.CrtYd" user "B.Courtyard") (47 "F.CrtYd" user "F.Courtyard")
    (48 "B.Fab" user) (49 "F.Fab" user))
  (setup (pad_to_mask_clearance 0))
  (net 0 "")
'''
# ---- keep-out check: chip courtyards against the back-side parts of every key
SOCKET_BODY = (-8.6, -7.9, 7.4, -0.9)          # Kailh socket body incl. pads, front view, switch frame

def to_key(k, x, y):
    """Board position of a point already in key-frame coordinates (no flip applied)."""
    r = math.radians(k["a"])
    return (k["kx"] + x*math.cos(r) - y*math.sin(r), k["ky"] + x*math.sin(r) + y*math.cos(r))

def rect(x0, y0, x1, y1): return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

def key_keepouts(k):
    """Back-side keep-out polygons of a key, in board coordinates."""
    polys = [[place(k, p) for p in rect(*SOCKET_BODY)]]           # place() applies SWITCH_FLIP
    for (cx, cy), pads, (pw, ph) in ((LED_AT, LED_PADS, LED_PAD_SIZE), (diode_at(k), DIODE_PADS, DIODE_PAD_SIZE)):
        xs = [px for _, px in pads]
        polys.append([place(k, p) for p in rect(cx + min(xs) - pw/2, cy - ph/2, cx + max(xs) + pw/2, cy + ph/2)])
    hw, hh = LED_HOLE
    polys.append([place(k, p) for p in rect(LED_AT[0] - hw/2, LED_AT[1] - hh/2, LED_AT[0] + hw/2, LED_AT[1] + hh/2)])
    for x, y, d in holes(k):                                         # holes() already applied SWITCH_FLIP
        r = STAB_KEEP.get(d, d/2)
        polys.append([to_key(k, *p) for p in rect(x - r, y - r, x + r, y + r)])
    return polys

def separated(A, B, gap):
    """True if convex polygons A and B are at least gap apart (separating axis test)."""
    for P in (A, B):
        for i in range(len(P)):
            (x1, y1), (x2, y2) = P[i], P[(i+1) % len(P)]
            nx, ny = y2 - y1, x1 - x2; L = math.hypot(nx, ny); nx, ny = nx/L, ny/L
            pa = [nx*x + ny*y for x, y in A]; pb = [nx*x + ny*y for x, y in B]
            if min(pb) - max(pa) >= gap or min(pa) - max(pb) >= gap: return True
    return False

IC_GAP = 0.25

def _ic_clear(court, g, others):
    if not all(separated(court, poly, IC_GAP) for k in K if k["g"] == g for poly in key_keepouts(k)): return False
    if any(not separated(court, d["court"], 1.0) for d in others): return False
    return inside_outline(court, g, 1.0)

if SQUARE_PARTS:
    # a square chip no longer fits the spot chosen for it at the key angle: move each
    # to the nearest free spot (0.25 mm steps) around its target
    ic_offs = sorted(((i * 0.25 / P, j * 0.25 / P) for i in range(-60, 61) for j in range(-30, 31)),
                     key=lambda d: math.hypot(*d))
    for i, c in enumerate(IC_PLACED):
        ref, fpd, lib, value, g, xu, yu, rot, pins = next(t for t in ICS if t[0] == c["ref"])
        for dx, dy in ic_offs:
            gx, gy, _ = geom.place(g, xu + dx, yu + dy)
            fx, fy = gx + ox, gy + oy
            court = kicad_mod.courtyard_board(c["fp"], fx, fy, c["ka"])
            if _ic_clear(court, g, IC_PLACED[:i]):
                c.update(fx=fx, fy=fy, court=court); break
        else:
            raise AssertionError(f"no square spot for {ref}")
        print(f"{ref} square at ({c['fx']:.2f}, {c['fy']:.2f}) angle {c['ka']:g}, moved {math.hypot(dx, dy) * P:.1f} mm")

for i, c in enumerate(IC_PLACED):
    for k in K:
        for poly in key_keepouts(k):
            assert separated(c["court"], poly, IC_GAP), f'{c["ref"]} too close to {k["ref"]} ({k["l"]})'
    for d in IC_PLACED[i+1:]:
        assert separated(c["court"], d["court"], IC_GAP), f'{c["ref"]} overlaps {d["ref"]}'

# ---- support parts and connectors (all on the back). Each part is packed into
# the nearest free spot to its target: courtyard 0.25 mm clear of every key part,
# PART_GAP clear of other parts (room for one track) and IC_RING clear of the ICs
# (room for a ring of fanout vias), inside the board outline; parts with through
# holes also stay out of every switch's 14 mm footprint on the front.
PART_GAP = 0.6
IC_RING = 1.0
# The LED drivers have 13-16 LED lines plus power and I2C leaving a 0.4 mm-pitch
# QFN in a 12 mm strip: keep a wider part-free ring for their fan-out vias.
IC_RING_AT = {"U3": 2.5, "U4": 2.5}
def _fp(name): return kicad_mod.load(os.path.join(LIBDIR, name + ".kicad_mod"))
PKG = {  # key: (lib id, footprint)
    "C0402": ("Capacitor_SMD:C_0402_1005Metric", _fp("C_0402_1005Metric")),
    "C0805": ("Capacitor_SMD:C_0805_2012Metric", _fp("C_0805_2012Metric")),
    "R0402": ("Resistor_SMD:R_0402_1005Metric", _fp("R_0402_1005Metric")),
    "F1206": ("Fuse:Fuse_1206_3216Metric", _fp("Fuse_1206_3216Metric")),
    "SOT235": ("Package_TO_SOT_SMD:SOT-23-5", _fp("SOT-23-5")),
    "SOT236": ("Package_TO_SOT_SMD:SOT-23-6", _fp("SOT-23-6")),
    "SOIC8": ("Package_SO:SOIC-8_5.3x5.3mm_P1.27mm", _fp("SOIC-8_5.3x5.3mm_P1.27mm")),
    "XTAL": ("Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", _fp("Crystal_SMD_3225-4Pin_3.2x2.5mm")),
    "USBC": ("Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", _fp("USB_C_Receptacle_HRO_TYPE-C-31-M-12")),
    "BTN": ("Button_Switch_SMD:SW_Push_1P1T_NO_CK_KMR2", _fp("SW_Push_1P1T_NO_CK_KMR2")),
    "TP": ("TestPoint:TestPoint_Pad_D1.0mm", _fp("TestPoint_Pad_D1.0mm")),
}
_count = {}
def _ref(prefix, start=1):
    _count[prefix] = _count.get(prefix, start - 1) + 1
    return f"{prefix}{_count[prefix]}"
PARTS = []
def add_part(prefix, pkg, value, g, at, nets, rots=(0, 90), fixed=False, start=1, mouth=None, ref=None,
             pin=False):
    PARTS.append(dict(ref=ref or _ref(prefix, start), pkg=pkg, value=value, g=g, at=at, nets=nets, rots=rots,
                      fixed=fixed, mouth=mouth, pin=pin))
def cap(value, g, at, rail, pkg="C0402", pin=False): add_part("C", pkg, value, g, at, {"1": rail, "2": "GND"}, pin=pin)
def res(value, g, at, a, b, pin=False): add_part("R", "R0402", value, g, at, {"1": a, "2": b}, pin=pin)

def ic_target(ref, x, y):
    """Layout-grid point (U) of a point given in an IC's own front-view frame (mm,
    as in its datasheet / .kicad_mod; the IC is on the back, so x is mirrored)."""
    c = next(c for c in IC_PLACED if c["ref"] == ref)
    return to_layout(c["g"], *kicad_mod.to_board(c["fx"], c["fy"], c["ka"], -x, y))

def to_layout(g, bx, by):
    """Layout-grid point (U) of half g for board point (bx, by) mm."""
    (x0, y0, _), (x1, y1, _), (x2, y2, _) = (geom.place(g, u, v) for u, v in ((0, 0), (1, 0), (0, 1)))
    bx, by = bx - ox - x0, by - oy - y0                     # place() is a rigid map: invert its 2x2 part
    ax, ay, cx_, cy_ = x1 - x0, y1 - y0, x2 - x0, y2 - y0
    det = ax * cy_ - cx_ * ay
    return ((bx * cy_ - cx_ * by) / det, (ax * by - bx * ay) / det)

def pin_target(ref, pins, d=1.8):
    """Layout-grid target d mm straight out from the middle of the given pins of an
    IC (pins along one side, pin names as in its footprint)."""
    c = next(c for c in IC_PLACED if c["ref"] == ref)
    pads = [q for q in c["fp"]["pads"] if q["name"] in [str(n) for n in pins]]
    x = sum(q["x"] for q in pads) / len(pads); y = sum(q["y"] for q in pads) / len(pads)
    if abs(x) >= abs(y): x += math.copysign(d, x)
    else: y += math.copysign(d, y)
    return ic_target(ref, x, y)

def conn_target(ref, pins, d):
    """Target for a part serving the given pins of a placed connector (one whose
    pose is known when the packing reaches the part: a fixed one): d mm behind
    the middle of those pins, away from the connector's mouth (its local +y).
    Returned as a callable; the packing loop resolves it."""
    def at():
        pt = next(pt for pt in PARTS if pt["ref"] == ref)
        pads = [q for q in PKG[pt["pkg"]][1]["pads"] if q["name"] in pins]
        x = sum(q["x"] for q in pads) / len(pads); y = min(q["y"] for q in pads) - d
        return to_layout(pt["g"], *kicad_mod.to_board(pt["fx"], pt["fy"], pt["ka"], -x, y))
    return at

U2_AT = (3.4, 1.25)

# USB-C to the computer on the back edge, mouth flush with it (the shell front is 3.65 mm
# in front of the footprint origin)
Y_MOUTH = -geom.PAD_BACK + geom.WALL_PCB
def back_edge_at(x): return (x / P, (Y_MOUTH + 3.65) / P)
USB_AT = back_edge_at(geom.USB_X)
add_part("J", "USBC", "USB-C HRO TYPE-C-31-M-12", "R", USB_AT,
         {"A4": "VBUS", "A9": "VBUS", "B4": "VBUS", "B9": "VBUS", "A1": "GND", "A12": "GND", "B1": "GND",
          "B12": "GND", "SH": "GND", "A5": "CC1", "B5": "CC2", "A6": "USB_DP_C", "B6": "USB_DP_C",
          "A7": "USB_DM_C", "B7": "USB_DM_C"}, rots=(180,), fixed=True, mouth=3.65)
# Link between the halves (split keyboard): a USB-C receptacle on the back edge of
# each half, 20 mm from the split, used only as a 4-wire cable, never as USB. On the
# back edge, so the halves can be pushed together and the cable runs behind them.
# Pins: VBUS = +5V (right side through
# its own PTC), GND, D+ = I2C_SDA, D- = I2C_SCL. A6/B6 and A7/B7 are joined in the
# receptacle, so the cable works either way round; CC is left open. USBLC6-2SC6 clamps
# both I2C lines at each end. The left half makes its own 3.3 V.
LINK_AT = {g: (geom.LINK_X[g] / P, -0.1) for g in "LR"}   # targets of the parts that are not aimed at a pin
def link_nets(vbus):
    return {"A4": vbus, "A9": vbus, "B4": vbus, "B9": vbus, "A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND",
            "SH": "GND", "A6": "I2C_SDA", "B6": "I2C_SDA", "A7": "I2C_SCL", "B7": "I2C_SCL"}
add_part("J", "USBC", "USB-C HRO TYPE-C-31-M-12", "R", back_edge_at(geom.LINK_X["R"]), link_nets("LINK_VBUS"), rots=(180,), fixed=True, mouth=3.65)
add_part("J", "USBC", "USB-C HRO TYPE-C-31-M-12", "L", back_edge_at(geom.LINK_X["L"]), link_nets("+5V"), rots=(180,), fixed=True, mouth=3.65)
add_part("F", "F1206", "PTC 500mA", "R", LINK_AT["R"], {"1": "+5V", "2": "LINK_VBUS"}, ref="F2")
for g, ref in (("R", "U8"), ("L", "U9")):
    add_part("U", "SOT236", "USBLC6-2SC6", g, LINK_AT[g], {"1": "I2C_SDA", "6": "I2C_SDA", "3": "I2C_SCL",
                                                         "4": "I2C_SCL", "5": "+5V", "2": "GND"}, ref=ref)

# USB protection, fuse, CC resistors, series resistors, 3V3 regulator (next to the USB-C).
# The ESD clamp, the CC resistors and the fuse aim at the J1 pins they serve and are
# packed with the other pin-aimed parts (J1 is fixed, so its pose is known by then).
add_part("U", "SOT236", "USBLC6-2SC6", "R", conn_target("J1", ("A6", "A7", "B6", "B7"), 2.6),
         {"1": "USB_DP_C", "6": "USB_DP_C", "3": "USB_DM_C", "4": "USB_DM_C", "5": "VBUS", "2": "GND"}, start=5, pin=True)
res("5.1k", "R", conn_target("J1", ("A5",), 2.0), "CC1", "GND", pin=True)
res("5.1k", "R", conn_target("J1", ("B5",), 2.0), "CC2", "GND", pin=True)
add_part("F", "F1206", "PTC 500mA", "R", conn_target("J1", ("A4", "A9", "B4", "B9"), 4.5), {"1": "VBUS", "2": "+5V"},
         ref="F1", pin=True)
res("27", "R", pin_target("U1", [47]), "USB_DP_C", "USB_DP", pin=True)    # series resistors at the RP2040
res("27", "R", pin_target("U1", [46]), "USB_DM_C", "USB_DM", pin=True)
add_part("U", "SOT235", "ME6211C33M5G-N", "R", (9.6, 1.25), {"1": "+5V", "3": "+5V", "2": "GND", "5": "+3V3"})
cap("1uF", "R", (9.6, 1.25), "+5V")
cap("1uF", "R", (9.6, 1.25), "+3V3")

# RP2040: flash, crystal, decoupling, BOOTSEL/RESET, SWD, I2C pull-ups. Each part
# aims at the RP2040 pin it serves (pin_target; the chip is on the back, so its
# pins run 1-14 down the right side, 15-28 right to left along the bottom, 29-42
# up the left side, 43-56 left to right along the top) and is packed before the
# other parts (pin=True), so decoupling sits at its pin and the autorouter has
# short, direct connections to make. Order of the calls = reference numbers.
U1P = lambda *pins, d=1.8: pin_target("U1", pins, d)
add_part("U", "SOIC8", "W25Q128JVS", "R", U1P(51, 52, 53, 54, 55, 56, d=5.0),
         {"1": "QSPI_SS", "2": "QSPI_SD1", "3": "QSPI_SD2", "4": "GND",
          "5": "QSPI_SD0", "6": "QSPI_SCLK", "7": "QSPI_SD3", "8": "+3V3"}, pin=True)
cap("100nF", "R", U1P(51, 52, 53, 54, 55, 56, d=5.0), "+3V3", pin=True)       # flash VCC
add_part("Y", "XTAL", "12MHz ABM8-272-T3", "R", U1P(20, 21, d=4.0), {"1": "XIN", "3": "XOUT_X", "2": "GND", "4": "GND"},
         pin=True)
cap("15pF", "R", U1P(20), "XIN", pin=True)
cap("15pF", "R", U1P(21), "XOUT_X", pin=True)
res("1k", "R", U1P(21), "XOUT", "XOUT_X", pin=True)
for n in (1, 10, 22, 33, 42, 49, 48):                                         # IOVDD x6 (ADC_AVDD 43 shares 42's), USB_VDD
    cap("100nF", "R", U1P(n), "+3V3", pin=True)
for n in (23, 50): cap("100nF", "R", U1P(n), "+1V1", pin=True)                 # DVDD x2
cap("1uF", "R", U1P(44), "+3V3", pin=True)                                     # VREG_VIN
cap("1uF", "R", U1P(45), "+1V1", pin=True)                                     # VREG_VOUT
res("1k", "R", U1P(56), "QSPI_SS", "BOOTSEL", pin=True)
add_part("SW", "BTN", "BOOTSEL", "R", U1P(56, d=5.0), {"1": "BOOTSEL", "2": "GND"}, start=geom.N_KEYS['L'] + geom.N_KEYS['R'] + 1)
add_part("SW", "BTN", "RESET", "R", U1P(26, d=5.0), {"1": "RUN", "2": "GND"}, start=geom.N_KEYS['L'] + geom.N_KEYS['R'] + 1)
for n, pin in (("SWCLK", 24), ("SWDIO", 25), ("GND", 19)):
    add_part("TP", "TP", n, "R", U1P(pin, d=4.0), {"1": n})
res("2.2k", "R", U1P(2), "I2C_SDA", "+3V3", pin=True)                         # GP0
res("2.2k", "R", U1P(3), "I2C_SCL", "+3V3", pin=True)                         # GP1

# LED drivers: R_EXT, VCC bulk, 0.47uF + 0.1uF on PVCC x2, AVCC, DVCC, 0.47uF on VIO.
# Each part aims at its own pin, kept off the three sides the LED lines leave from
# (front view: SW on the left, CS on the bottom and right; power and I2C on top):
# AVCC 37, DVCC 38, VIO 39 and the bulk cap above the top side, PVCC 20/29 at the
# bottom-right corner, R_EXT 35 at the top-right corner.
DRV_TARGETS = {"rext": (6.5, -5.5), "bulk": (-1.5, -7.0), "vio": (0.8, -7.0),
               "pvcc": [(6.5, 6.5), (6.5, 6.5)], "vcc": [(2.0, -7.0), (3.2, -7.0)]}
for g, ref in (("L", "U3"), ("R", "U4")):
    T = lambda xy: ic_target(ref, *xy)
    res("20k", g, T(DRV_TARGETS["rext"]), f"{g}_DRV_REXT", "GND")
    cap("22uF", g, T(DRV_TARGETS["bulk"]), "+5V", pkg="C0805")
    for xy in DRV_TARGETS["pvcc"] + DRV_TARGETS["vcc"]:
        cap("470nF", g, T(xy), "+5V"); cap("100nF", g, T(xy), "+5V")
    cap("470nF", g, T(DRV_TARGETS["vio"]), "+3V3")
# MCP23017 decoupling
cap("100nF", "L", U2_AT, "+3V3")
# left half 3.3 V regulator (MCP23017 and the IS31FL3733 VIO): the link carries only 5 V
add_part("U", "SOT235", "ME6211C33M5G-N", "L", U2_AT, {"1": "+5V", "3": "+5V", "2": "GND", "5": "+3V3"}, ref="U10")
cap("1uF", "L", U2_AT, "+5V")
cap("1uF", "L", U2_AT, "+3V3")

FRONT_SQ = 7.5   # half size of the switch footprint kept free of through holes on the front
def part_pose(pt, xu, yu, rot):
    gx, gy, a = geom.place(pt["g"], xu, yu)
    if SQUARE_PARTS and not pt["mouth"]: a = 0              # connectors keep their edge's angle
    return gx + ox, gy + oy, round(-(a + rot), 3)

def body_court(fpd, pt):
    """Courtyard, cut back to the shell front for an edge connector."""
    x0, y0, x1, y1 = fpd["courtyard"]
    return dict(fpd, courtyard=(x0, y0, x1, pt["mouth"])) if pt["mouth"] else fpd

PLACED = [dict(ref=c["ref"], court=c["court"], gap=IC_RING_AT.get(c["ref"], IC_RING)) for c in IC_PLACED]
KEY_POLYS = [(k, key_keepouts(k)) for k in K]
FRONT_POLYS = [[to_key(k, *p) for p in rect(-FRONT_SQ, -FRONT_SQ, FRONT_SQ, FRONT_SQ)] for k in K]
def fits(court, holes, g, pt):
    # parts with more than 3 pads get a pin-1 dot on the silkscreen, 0.5 mm outside
    # their courtyard (kicad_mod.back_footprint): keep those further from the edge
    margin = 1.0 if len(PKG[pt["pkg"]][1]["pads"]) > 3 else 0.3
    if not inside_outline(court, g, margin): return False
    cx = sum(p[0] for p in court) / 4; cy = sum(p[1] for p in court) / 4
    for k, polys in KEY_POLYS:
        if math.hypot(k["kx"] - cx, k["ky"] - cy) > 45: continue
        if not all(separated(court, poly, IC_GAP) for poly in polys): return False
    for q in PLACED:
        if not separated(court, q["court"], q["gap"]): return False
    for x, y, r in holes:
        sq = [(x - r, y - r), (x + r, y - r), (x + r, y + r), (x - r, y + r)]
        if not all(separated(sq, f, 0.3) for f in FRONT_POLYS): return False
    return True

STEP = 0.5 / P                                      # 0.5 mm search grid
OFFS = sorted(((i*STEP, j*STEP) for i in range(-90, 91) for j in range(-60, 61)), key=lambda d: math.hypot(*d))
def poses(pt):
    for dx, dy in ([(0, 0)] if pt["fixed"] else OFFS):
        for rot in pt["rots"]:
            yield part_pose(pt, pt["at"][0] + dx, pt["at"][1] + dy, rot)

# USB-C pair joins. The receptacle's pad row reads B7 A6 A7 B6 (D-, D+, D-, D+): each
# pair encloses a pad of the other, which Freerouting could not join (it left every
# A6-B6 / A7-B7 pair open). Pre-route them, locked, in the footprint's own frame
# (front view, mm; pads at y -4.045, 1.45 long, the mouth towards +y): D- goes from
# B7 and A7 to a via each just behind the row, the vias joined on In2.Cu; D+ runs on
# B.Cu from A6 back around the A7 via to B6. Clearances >= 0.15 to copper and >= 0.25
# to the via holes. JOIN_KEEP keeps the packed parts off the area.
JOIN_W = 0.2
JOIN_DP = [(-0.25, -4.045), (-0.25, -6.3), (1.2, -6.3), (1.2, -5.35), (0.75, -4.9), (0.75, -4.045)]
JOIN_DM_VIAS = [(-1.05, -5.6), (0.4, -5.6)]
JOIN_DM_STUBS = [[(-0.75, -4.045), (-0.75, -4.9), (-1.05, -5.6)], [(0.25, -4.045), (0.4, -5.6)]]
JOIN_KEEP = (-1.5, -6.55, 1.45, -3.3)       # x0, y0, x1, y1
JOIN_KEEP_GAP = 0.3

def usbc_local(pt, x, y):
    """Board point of a point in a back-mounted USB-C footprint's front-view frame."""
    return kicad_mod.to_board(pt["fx"], pt["fy"], pt["ka"], -x, y)

def usbc_keepout(pt):
    x0, y0, x1, y1 = JOIN_KEEP
    return [usbc_local(pt, x, y) for x, y in rect(x0, y0, x1, y1)]

def usbc_joins(pt):
    """Locked tracks and vias that join the A6/B6 and A7/B7 pairs of a USB-C part."""
    dp, dm = NETS[pt["nets"]["A6"]], NETS[pt["nets"]["A7"]]
    assert pt["nets"]["B6"] == pt["nets"]["A6"] and pt["nets"]["B7"] == pt["nets"]["A7"]
    def seg(a, b, layer, net):
        (ax, ay), (bx, by) = usbc_local(pt, *a), usbc_local(pt, *b)
        return (f'  (segment (start {ax:.4f} {ay:.4f}) (end {bx:.4f} {by:.4f}) (width {JOIN_W}) '
                f'(layer "{layer}") (locked yes) (net {net}))')
    out = [seg(a, b, "B.Cu", dp) for a, b in zip(JOIN_DP, JOIN_DP[1:])]
    for stub in JOIN_DM_STUBS:
        out += [seg(a, b, "B.Cu", dm) for a, b in zip(stub, stub[1:])]
    out.append(seg(JOIN_DM_VIAS[0], JOIN_DM_VIAS[1], "In2.Cu", dm))
    for v in JOIN_DM_VIAS:
        x, y = usbc_local(pt, *v)
        out.append(f'  (via (at {x:.4f} {y:.4f}) (size 0.6) (drill 0.3) (layers "F.Cu" "B.Cu") (locked yes) (net {dm}))')
    return out

# packing order: fixed connectors, then parts aimed at an RP2040 pin, then the rest
for pt in sorted(PARTS, key=lambda pt: 0 if pt["fixed"] else 1 if pt["pin"] else 2):
    lib, fpd = PKG[pt["pkg"]]
    if callable(pt["at"]): pt["at"] = pt["at"]()            # target relative to a part placed by now
    cfp = body_court(fpd, pt)
    ok = None
    for fx, fy, ka in poses(pt):
        court = kicad_mod.courtyard_board(cfp, fx, fy, ka)
        if pt["mouth"]:
            body = [p for p in court if edge_dist(p, OUTLINE[pt["g"]]) < -0.05]
            assert not body, f'{pt["ref"]} sticks out of the board'
            for k, polys in KEY_POLYS:
                for poly in polys: assert separated(court, poly, IC_GAP), f'{pt["ref"]} too close to {k["ref"]} ({k["l"]})'
            assert all(separated([(x - r, y - r), (x + r, y - r), (x + r, y + r), (x - r, y + r)], f, 0.3)
                       for x, y, r in kicad_mod.holes_board(fpd, fx, fy, ka) for f in FRONT_POLYS), f'{pt["ref"]} pins under a switch'
            ok = (fx, fy, ka, court); break
        if fits(court, kicad_mod.holes_board(fpd, fx, fy, ka), pt["g"], pt):
            ok = (fx, fy, ka, court); break
    assert ok, f'no room for {pt["ref"]} ({pt["value"]}) near {pt["at"]} on half {pt["g"]}'
    pt["fx"], pt["fy"], pt["ka"], pt["court"] = ok
    pt["lib"], pt["fp"] = lib, fpd
    PLACED.append(dict(ref=pt["ref"], court=kicad_mod.courtyard_board(fpd, pt["fx"], pt["fy"], pt["ka"]), gap=PART_GAP))
    if pt["pkg"] == "USBC":
        PLACED.append(dict(ref=pt["ref"] + " joins", court=usbc_keepout(pt), gap=JOIN_KEEP_GAP))
    for n in pt["nets"].values(): net_id(n)

EDGE = {g: [f'  (gr_line (start {a[0]:.3f} {a[1]:.3f}) (end {b[0]:.3f} {b[1]:.3f}) (stroke (width 0.1) (type solid)) (layer "Edge.Cuts"))'
            for a, b in zip(OUTLINE[g], OUTLINE[g][1:] + OUTLINE[g][:1])] for g in "LR"}

KS = sorted(K, key=lambda k: int(k["ref"][2:]))
# A split keyboard: one PCB per half, each its own board file (same absolute
# coordinates as the combined layout: rows level, right half geom.HALF_GAP further right).
HALF_NAME = {"L": "left", "R": "right"}

# 4-layer stack: F.Cu signal, In1.Cu solid GND plane, In2.Cu signal (power and
# leftovers), B.Cu signal with every part. The plane is a zone over the whole
# outline; KiCad fills it (route_board.py import, or B in pcbnew) and the Specctra
# export hands it to Freerouting as a plane, so GND pins just drop a via.
def gnd_plane(g):
    pts = " ".join(f"(xy {x:.3f} {y:.3f})" for x, y in OUTLINE[g])
    return (f'  (zone (net {NETS["GND"]}) (net_name "GND") (layer "In1.Cu") (hatch edge 0.5)\n'
            f'    (connect_pads (clearance 0.25)) (min_thickness 0.25) (filled_areas_thickness no)\n'
            f'    (fill yes (thermal_gap 0.3) (thermal_bridge_width 0.3) (island_removal_mode 0))\n'
            f'    (polygon (pts {pts})))')
HALF_OF = {}
for k in KS:
    for r in (k["ref"], "D" + k["ref"][2:], "LED" + k["ref"][2:]): HALF_OF[r] = k["g"]
HALF_OF.update({c["ref"]: c["g"] for c in IC_PLACED})
HALF_OF.update({pt["ref"]: pt["g"] for pt in PARTS})
for g in "LR":
    ks = [k for k in KS if k["g"] == g]
    used = {n for k in ks for n in list(k["sw_nets"].values()) + list(k["d_nets"].values()) + list(k["led_nets"].values())}
    used |= {n for c in IC_PLACED if c["g"] == g for n in c["pins"].values()}
    used |= {n for pt in PARTS if pt["g"] == g for n in pt["nets"].values()}
    body = (hdr + "".join(f'  (net {i} "{name}")\n' for name, i in NETS.items() if name in used)
            + "\n".join(fp(k) for k in ks) + "\n" + "\n".join(diode_fp(k) for k in ks) + "\n"
            + "\n".join(led_fp(k) for k in ks) + "\n"
            + "\n".join(kicad_mod.back_footprint(c["fp"], c["lib"], c["ref"], c["value"], c["fx"], c["fy"], c["ka"], c["pins"], NETS)
                        for c in IC_PLACED if c["g"] == g) + "\n"
            + "\n".join(kicad_mod.back_footprint(pt["fp"], pt["lib"], pt["ref"], pt["value"], pt["fx"], pt["fy"], pt["ka"], pt["nets"], NETS)
                        for pt in PARTS if pt["g"] == g) + "\n" + "\n".join(EDGE[g]) + "\n)\n")
    joins = [j for pt in PARTS if pt["g"] == g and pt["pkg"] == "USBC" for j in usbc_joins(pt)]
    body = body[:-3] + "\n" + "\n".join(joins) + "\n" + gnd_plane(g) + "\n)\n"
    assert body.count("(") == body.count(")"), f"unbalanced parentheses in the {HALF_NAME[g]} board"
    open(outp(f"ergo_tkl_{HALF_NAME[g]}.kicad_pcb"), "w").write(body)
    print(f"board {HALF_NAME[g]}: {len(ks)} keys, {sum(HALF_OF[r] == g for r in HALF_OF)} parts, {len(used)} nets")

# ---- KiCad project file: JLCPCB design rules and net classes (KiCad 7/8 format).
# Rules sit a little above JLCPCB's minimums (0.127 mm track/space, 0.3 mm via drill,
# 0.3 mm copper to a routed edge). The LED pads are exactly 0.3 mm from their cutouts.
# Tracks must enter the 0.4 mm pitch QFN pins (0.2 mm pads, 0.2 mm gaps) without
# breaking clearance, and Freerouting does not neck down at pins: so clearance 0.15
# and at most 0.25 mm tracks (still about 0.8 A on 1 oz outer copper).
def netclass(name, track, clearance=0.15, via=(0.6, 0.3), dp=(0.2, 0.2)):
    return {"name": name, "clearance": clearance, "track_width": track, "via_diameter": via[0], "via_drill": via[1],
            "diff_pair_width": dp[0], "diff_pair_gap": dp[1], "diff_pair_via_gap": 0.25, "microvia_diameter": 0.3,
            "microvia_drill": 0.1, "bus_width": 12, "wire_width": 6, "line_style": 0,
            "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)"}
POWER_NETS = ["VBUS", "LINK_VBUS", "+5V", "+3V3", "+1V1", "GND"]
USB_NETS = ["USB_DP", "USB_DM", "USB_DP_C", "USB_DM_C"]
assert all(n in NETS for n in POWER_NETS + USB_NETS)
# Chip-area nets (I2C, crystal, QSPI, RUN/BOOTSEL, SWD, CC, R_EXT, ...): everything but
# the key matrix. route_board.py has Freerouting route these classes first.
MATRIX_NET = re.compile(r"^[LR]_(ROW|COL|LED_SW|LED_CS)\d+$|^Net-\(D\d+-A\)$")
CHIP_NETS = sorted(n for n in NETS if not MATRIX_NET.match(n) and n not in POWER_NETS + USB_NETS)
print("chip nets", len(CHIP_NETS))
PRO = {
    "board": {"design_settings": {
        "defaults": {"board_outline_line_width": 0.05, "copper_line_width": 0.2, "silk_line_width": 0.15},
        # min track 0.127 (5 mil, a safe JLCPCB minimum): the autorouter necks tracks down
        # into the 0.4 mm-pitch QFN pads, and route_board.py widens those necks to this value
        "rules": {"min_clearance": 0.15, "min_track_width": 0.127, "min_connection": 0.127,
                  "min_copper_edge_clearance": 0.3, "min_via_diameter": 0.5, "min_via_annular_width": 0.1,
                  "min_through_hole_diameter": 0.3, "min_hole_clearance": 0.25, "min_hole_to_hole": 0.25,
                  "min_silk_clearance": 0.0, "min_text_height": 0.6, "min_text_thickness": 0.08,
                  "solder_mask_to_copper_clearance": 0.0, "allow_blind_buried_vias": False, "allow_microvias": False},
        "rule_severities": {"lib_footprint_issues": "ignore", "lib_footprint_mismatch": "ignore"},
        "track_widths": [0.0, 0.127, 0.15, 0.2, 0.25, 0.4, 0.6],  # 0.127/0.15: hand routing at 0.4 mm-pitch pins
        "via_dimensions": [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.6, "drill": 0.3}, {"diameter": 0.8, "drill": 0.4}],
        "diff_pair_dimensions": [{"gap": 0.0, "via_gap": 0.0, "width": 0.0}]}},
    "net_settings": {
        "classes": [netclass("Default", 0.2), netclass("Power", 0.25), netclass("USB", 0.25, dp=(0.25, 0.15)),
                    netclass("Chip", 0.2)],
        "netclass_patterns": [{"netclass": "Power", "pattern": n} for n in POWER_NETS]
                             + [{"netclass": "USB", "pattern": n} for n in USB_NETS]
                             + [{"netclass": "Chip", "pattern": n} for n in CHIP_NETS],
        "meta": {"version": 3}},
    "meta": {"filename": "", "version": 1},
}
import json
for g in "LR":
    name = f"ergo_tkl_{HALF_NAME[g]}"
    PRO["meta"]["filename"] = name + ".kicad_pro"
    open(outp(name + ".kicad_pro"), "w").write(json.dumps(PRO, indent=2) + "\n")
print("switches",len(K),"diodes",len(K),"leds",len(K),"left",sum(k["g"]=="L" for k in K),"right",sum(k["g"]=="R" for k in K))
print("matrix L %dx%d, R %dx%d, nets %d" % (*MATRIX["L"], *MATRIX["R"], len(NETS)))
print("ics", " ".join(f'{c["ref"]}={c["value"]}' for c in IC_PLACED))
# ---- bill of materials, grouped by value and footprint
bom = {}
def bom_add(ref, value, lib): bom.setdefault((value, lib), []).append(ref)
for k in KS:
    n = k["ref"][2:]
    bom_add(k["ref"], "Kailh MX hot-swap socket CPG151101S11", f'ErgoTKL:SW_MX_Hotswap_Kailh_{k["w"]:g}u')
    bom_add("D" + n, "1N4148W", "ErgoTKL:D_SOD-123")
    bom_add("LED" + n, "LED 1206 reverse-mount", "ErgoTKL:LED_1206_ReverseMount")
for c in IC_PLACED: bom_add(c["ref"], c["value"], c["lib"])
for pt in PARTS: bom_add(pt["ref"], pt["value"], pt["lib"])
def refkey(r): m = re.match(r"([A-Z]+)(\d+)", r); return (m.group(1), int(m.group(2)))
# supplier data: lib/lcsc.csv, matched on the value, else on the footprint
LCSC = {r["match"]: r for r in csv.DictReader(open(os.path.join(LIBDIR, "..", "lcsc.csv"), newline=""))}
with open(outp("bom.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["qty", "value", "footprint", "refs", "lcsc", "mpn", "manufacturer", "note"])
    for (value, lib), refs in sorted(bom.items(), key=lambda kv: refkey(min(kv[1], key=refkey))):
        sup = LCSC.get(value) or LCSC.get(lib)
        assert sup is not None, f"no lib/lcsc.csv entry for {value} / {lib}"
        refs.sort(key=refkey)
        w.writerow([len(refs), value, lib, " ".join(refs), sup["lcsc"], sup["mpn"], sup["manufacturer"], sup["note"]])
print("support parts", len(PARTS), "nets", len(NETS))
print("bom lines", len(bom), "parts", sum(len(v) for v in bom.values()))

# ---- JLCPCB assembly files: jlc_cpl.csv (pick and place) and jlc_bom.csv.
# Same convention as KiCad 7's "Component Placement" CSV export: absolute board
# coordinates in mm (export the Gerbers without the drill/place file origin), Y
# negated so it points up, rotation = footprint orientation, also on the back.
# Every assembled part sits on the back. The hot-swap socket is not centred on
# its switch: its centroid is the midpoint of its two pads.
def norm_rot(a): return round(a % 360, 3) % 360
cpl = []                                            # (ref, x, y, rotation)
for k in KS:
    n = k["ref"][2:]; a = k["ka"] + (180 if SWITCH_FLIP else 0)
    sx, sy = place(k, ((SOCKET_PADS[0][1] + SOCKET_PADS[1][1]) / 2, (SOCKET_PADS[0][2] + SOCKET_PADS[1][2]) / 2))
    cpl.append((k["ref"], sx, sy, a))
    cpl.append(("D" + n, *place(k, diode_at(k)), a))
    cpl.append(("LED" + n, *place(k, LED_AT), a))
cpl += [(c["ref"], c["fx"], c["fy"], c["ka"]) for c in IC_PLACED]
cpl += [(pt["ref"], pt["fx"], pt["fy"], pt["ka"]) for pt in PARTS]
lcsc_of = {}
for (value, lib), refs in bom.items():
    sup = LCSC.get(value) or LCSC.get(lib)
    for r in refs: lcsc_of[r] = (value, lib.split(":")[-1], sup["lcsc"])
cpl = [c for c in cpl if lcsc_of[c[0]][2]]          # parts without an LCSC number (test pads) are not placed
cpl.sort(key=lambda c: refkey(c[0]))
assert len(cpl) == len({c[0] for c in cpl})
for g in "LR":                                      # one set per PCB
    gcpl = [c for c in cpl if HALF_OF[c[0]] == g]
    with open(outp(f"jlc_cpl_{HALF_NAME[g]}.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for ref, x, y, a in gcpl:
            w.writerow([ref, f"{x:.3f}", f"{-y:.3f}", "Bottom", f"{norm_rot(a):g}"])
    jbom = {}
    for ref, *_ in gcpl:
        value, fpname, code = lcsc_of[ref]
        e = jbom.setdefault(code, [[], [], fpname]); e[1].append(ref)
        if value not in e[0]: e[0].append(value)
    with open(outp(f"jlc_bom_{HALF_NAME[g]}.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for code, (value, refs, fpname) in sorted(jbom.items(), key=lambda kv: refkey(min(kv[1][1], key=refkey))):
            w.writerow(["/".join(value), ",".join(sorted(refs, key=refkey)), fpname, code])
    print(f"jlc {HALF_NAME[g]}: parts", len(gcpl), "lines", len(jbom))

# ---- preview in KiCad-like dark style
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
fig,ax=plt.subplots(figsize=(15,9.4),dpi=130); fig.patch.set_facecolor("#001023"); ax.set_facecolor("#001023")
def rect(k,hw,hh):
    r=math.radians(k["a"])
    return [(k["kx"]+sx*math.cos(r)-sy*math.sin(r), k["ky"]+sx*math.sin(r)+sy*math.cos(r)) for sx,sy in [(-hw,-hh),(hw,-hh),(hw,hh),(-hw,hh)]]
for g in "LR":
    ax.add_patch(Polygon(OUTLINE[g],closed=True,fill=False,ec="#d0d2cd",lw=1.6))
for pt in PARTS:
    big = pt["pkg"] in ("USBC", "SOIC8", "BTN")
    ax.add_patch(Polygon(pt["court"],closed=True,fill=True,fc="#2a4a5a" if big else "#355",ec="#6cc6e0",lw=0.6))
    if big:
        cx=sum(p[0] for p in pt["court"])/4; cy=sum(p[1] for p in pt["court"])/4
        ax.text(cx,cy,pt["ref"],color="#cdeefa",fontsize=4.5,ha="center",va="center",rotation=pt["ka"])
for c in IC_PLACED:
    ax.add_patch(Polygon(c["court"],closed=True,fill=True,fc="#5a2a5a",ec="#e070e0",lw=1.0))
    cx=sum(p[0] for p in c["court"])/4; cy=sum(p[1] for p in c["court"])/4
    ax.text(cx,cy,c["ref"]+"\n"+c["value"].split("-")[0],color="#f4c8f4",fontsize=5.5,ha="center",va="center",rotation=c["ka"])
def pt(k,dx,dy):
    r=math.radians(k["a"]); return (k["kx"]+dx*math.cos(r)-dy*math.sin(r), k["ky"]+dx*math.sin(r)+dy*math.cos(r))
for k in K:
    ax.add_patch(Polygon(rect(k,k["w"]*P/2,P/2),closed=True,fill=False,ec="#c2c200",lw=0.6))
    ax.add_patch(Polygon(rect(k,7,7),closed=True,fill=False,ec="#5aa0a0",lw=0.9))
    pw,ph=SOCKET_PAD_SIZE
    for _,dx,dy in SOCKET_PADS:
        dx,dy=sw_xy(dx,dy)
        ax.add_patch(Polygon([pt(k,dx+sx,dy+sy) for sx,sy in [(-pw/2,-ph/2),(pw/2,-ph/2),(pw/2,ph/2),(-pw/2,ph/2)]],closed=True,color="#4d7fc4"))
    for (cx,cy),pads,(pw2,ph2),col in ((diode_at(k),DIODE_PADS,DIODE_PAD_SIZE,"#4d7fc4"),(LED_AT,LED_PADS,LED_PAD_SIZE,"#4d7fc4")):
        for _,px in pads:
            ax.add_patch(Polygon([pt(k,*sw_xy(cx+px+sx,cy+sy)) for sx,sy in [(-pw2/2,-ph2/2),(pw2/2,-ph2/2),(pw2/2,ph2/2),(-pw2/2,ph2/2)]],closed=True,color=col))
    lw2,lh2=LED_HOLE
    ax.add_patch(Polygon([pt(k,*sw_xy(LED_AT[0]+sx,LED_AT[1]+sy)) for sx,sy in [(-lw2/2,-lh2/2),(lw2/2,-lh2/2),(lw2/2,lh2/2),(-lw2/2,lh2/2)]],closed=True,fill=False,ec="#e08a2c",lw=0.7))
    for dx,dy,d in holes(k):
        x,y=pt(k,dx,dy); ax.add_patch(plt.Circle((x,y),d/2,fill=False,ec="#c8c800",lw=0.6))
    x,y=pt(k,0,2.6)
    ax.text(x,y,k["l"],color="#e6e6e6",fontsize=6.5,ha="center",va="center",rotation=k["ka"])
ax.set_aspect("equal"); ax.invert_yaxis(); ax.axis("off")
allx=[c[0] for g in "LR" for c in OUTLINE[g]]; ally=[c[1] for g in "LR" for c in OUTLINE[g]]
ax.set_xlim(min(allx)-15,max(allx)+15); ax.set_ylim(max(ally)+15,min(ally)-15)
ax.text(min(allx),min(ally)-8,"ergo_tkl.kicad_pcb  -  B.Cu pads: Kailh socket, LED, diode (blue), LED hole (orange), ICs (magenta), support parts (cyan), NPTH holes (yellow), 14 mm plate cutout (teal), key cell (yellow), Edge.Cuts (white)",color="#9ab",fontsize=9)
fig.savefig(outp("kicad_preview.png"),bbox_inches="tight",facecolor=fig.get_facecolor())
