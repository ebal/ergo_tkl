#!/usr/bin/env python3
# Copyright 2026 Evaggelos Balaskas
# SPDX-License-Identifier: GPL-2.0-or-later
"""Smoke test for the Ergo TKL generation pipeline.

Runs after gen_kicad.py and gen_qmk.py. Verifies that the generated files
exist, contain the expected number of keys/parts, and are internally
consistent. Intended for local use (`make test`) and CI.
"""
import argparse, csv, json, math, os, re, sys

from kicad_mod import parse_sexpr

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("--csv", default="out/keys_kicad.csv", help="generated keys_kicad.csv")
ap.add_argument("--pcb", nargs=2, metavar=("LEFT", "RIGHT"), default=["out/ergo_tkl_left.kicad_pcb", "out/ergo_tkl_right.kicad_pcb"])
ap.add_argument("--final", nargs=2, metavar=("LEFT", "RIGHT"), default=["out/ergo_tkl_left_final.kicad_pcb", "out/ergo_tkl_right_final.kicad_pcb"],
                help="finished boards, the ones to order")
ap.add_argument("--bom", default="out/bom.csv")
ap.add_argument("--qmk", default="firmware/ergo_tkl", help="QMK keyboard folder")
args = ap.parse_args()

errors = 0

def err(msg):
    global errors
    errors += 1
    print(f"ERROR: {msg}", file=sys.stderr)


def info(msg):
    print(f"OK: {msg}")


# ---- keys_kicad.csv ------------------------------------------------------------
if not os.path.exists(args.csv):
    sys.exit(f"keys CSV not found: {args.csv}")

keys = list(csv.DictReader(open(args.csv)))
if len(keys) != 88:
    err(f"expected 88 keys, found {len(keys)}")
else:
    info(f"keys_kicad.csv has {len(keys)} keys")

left = [k for k in keys if k["half"] == "L"]
right = [k for k in keys if k["half"] == "R"]
if len(left) != 40:
    err(f"expected 40 left keys, found {len(left)}")
if len(right) != 48:
    err(f"expected 48 right keys, found {len(right)}")

required_key_fields = {"ref", "label", "half", "width_u", "x_mm", "y_mm", "kicad_angle_deg", "row", "col", "led_sw", "led_cs"}
missing = required_key_fields - set(keys[0].keys())
if missing:
    err(f"keys CSV missing columns: {missing}")

# every LED (SW, CS) cell should be unique per half
leds = {}
for k in keys:
    key = (k["half"], k["led_sw"], k["led_cs"])
    if key in leds:
        err(f"duplicate LED cell {key} for {k['ref']} and {leds[key]}")
    leds[key] = k["ref"]

# matrix cells unique per half
cells = {}
for k in keys:
    key = (k["half"], k["row"], k["col"])
    if key in cells:
        err(f"duplicate matrix cell {key} for {k['ref']} and {cells[key]}")
    cells[key] = k["ref"]

# ---- PCB files -----------------------------------------------------------------
IS31_SW_PIN = [2, 3, 4, 6, 7, 8, 9, 10, 11, 13, 14, 15]
IS31_CS_PIN = [16, 17, 18, 19, 21, 22, 23, 24, 25, 26, 27, 28, 30, 31, 32, 33]
for path, n_keys in zip(args.pcb, (len(left), len(right))):
    if not os.path.exists(path):
        err(f"PCB file not found: {path}")
        continue
    text = open(path).read()
    n_footprints = text.count("\n  (footprint ")
    n_nets = len(set(re.findall(r'\(net \d+ "([^"]+)"\)', text)))
    info(f"{os.path.basename(path)}: {n_footprints} footprints, {n_nets} nets")
    # one switch, one diode and one LED per key on this half
    for part, what in (("ErgoTKL:SW_MX_Hotswap_Kailh", "switches"),
                       ("ErgoTKL:D_SOD-123", "diodes"),
                       ("ErgoTKL:LED_1206_ReverseMount", "LEDs")):
        n = text.count('footprint "' + part)
        if n != n_keys:
            err(f"{os.path.basename(path)}: {n} {what} footprints, expected {n_keys}")

    # LED wiring: every LED sits on the SW/CS nets of its keys_kicad.csv cell, and those nets
    # reach the matching pins of the half's driver (IS31FL3733 datasheet pin numbers)
    half = "L" if path == args.pcb[0] else "R"
    parts = {}
    for block in text.split("\n  (footprint ")[1:]:
        ref = re.search(r'\(fp_text reference "([^"]+)"', block)
        parts[ref.group(1)] = dict(re.findall(r'\(pad "([^"]+)"[^\n]*\(net \d+ "([^"]*)"\)\)', block))
    driver = parts.get("U3" if half == "L" else "U4", {})
    bad = []
    for k in (k for k in keys if k["half"] == half):
        led = parts.get("LED" + k["ref"][2:], {})
        for pad, net, pins in (("1", f"{half}_LED_CS{k['led_cs']}", IS31_CS_PIN), ("2", f"{half}_LED_SW{k['led_sw']}", IS31_SW_PIN)):
            n = int(net.rsplit("_", 1)[1][2:])
            if led.get(pad) != net:
                bad.append(f"LED{k['ref'][2:]} pad {pad} on {led.get(pad)}, not {net}")
            elif driver.get(str(pins[n - 1])) != net:
                bad.append(f"driver pin {pins[n - 1]} on {driver.get(str(pins[n - 1]))}, not {net}")
    # key matrix: the pins in matrix.c are the ones wired to the R_ROW / R_COL nets
    if half == "R":
        gpio_pin = {g: (2 + g if g < 8 else 3 + g if g < 16 else 11 + g if g < 22 else 12 + g) for g in range(30)}
        src = open(os.path.join(args.qmk, "matrix.c")).read()
        for name, net in (("right_rows", "R_ROW"), ("right_cols", "R_COL")):
            pins = [int(p) for p in re.findall(r"GP(\d+)", re.search(name + r"\[\w+\] = \{([^}]*)\}", src).group(1))]
            for i, g in enumerate(pins):
                if parts["U1"].get(str(gpio_pin[g])) != f"{net}{i}":
                    bad.append(f"matrix.c {name}[{i}] = GP{g}, but that pin is on {parts['U1'].get(str(gpio_pin[g]))}")
            if f"{net}{len(pins)}" in text or len(pins) == 0:
                bad.append(f"matrix.c {name} has {len(pins)} pins, the board has more")
    if bad:
        err(f"{os.path.basename(path)}: {len(bad)} wiring errors, first: {bad[0]}")
    else:
        info(f"{os.path.basename(path)}: every LED wired to its SW/CS driver pins" + (", key matrix pins match matrix.c" if half == "R" else ""))

# ---- stabilisers ---------------------------------------------------------------------
# Every key of 2U to 2.75U has all four Cherry holes, on the generated and the finished boards
STAB = {(sx * 11.938, y, d) for sx in (-1, 1) for y, d in ((-6.985, 3.05), (8.255, 4.0))}
wide = {k["ref"] for k in keys if float(k["width_u"]) >= 2}
if len(wide) != 6 or any(float(k["width_u"]) >= 3 for k in keys):
    err(f"expected 6 keys of 2U to 2.75U, found {sorted(wide)}")
for path in args.pcb + args.final:
    if not os.path.exists(path):
        continue
    seen = 0
    for block in re.split(r"\n\s+\(footprint ", open(path).read())[1:]:
        ref = re.search(r'(?:fp_text reference|property "Reference") "([^"]+)"', block).group(1)
        if ref not in wide:
            continue
        seen += 1
        found = {(float(x), float(y), float(d)) for x, y, d in re.findall(
            r'np_thru_hole circle\s+\(at ([-\d.]+) ([-\d.]+)[^)]*\)\s+\(size [^)]*\)\s+\(drill ([\d.]+)\)', block)}
        if not STAB <= found:
            err(f"{os.path.basename(path)}: {ref} lacks stabiliser holes {sorted(STAB - found)}")
    if seen != sum(k["ref"] in wide for k in (left if "left" in os.path.basename(path) else right)):
        err(f"{os.path.basename(path)}: {seen} stabilised keys found")
info(f"all 4 stabiliser holes on each of the {len(wide)} long keys")

# ---- finished boards -------------------------------------------------------------
# The routed *_final boards are the ones to order and are finished by hand: they must
# still hold the parts and nets of the generated boards, and each GND zone must have the
# board's shape and copper in it (KiCad's DRC says nothing about a pour that is empty).
def kids(node, name):
    return [c for c in node[1:] if isinstance(c, list) and c and c[0] == name]


def read_board(path):
    """({ref: (x, y, angle, layer, [(pad, net)])}, outline corners, [(layer, corners, filled area)] of the GND zones)."""
    root = parse_sexpr(open(path).read())
    pts = lambda n: [(float(p[1]), float(p[2])) for p in kids(kids(n, "pts")[0], "xy")]
    shoelace = lambda c: abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(c, c[1:] + c[:1]))) / 2
    parts = {}
    for f in kids(root, "footprint"):
        at = [float(v) for v in kids(f, "at")[0][1:]]
        ref = next((c[2] for c in kids(f, "property") + kids(f, "fp_text") if c[1].lower() == "reference"), None)
        pads = sorted((p[1], kids(p, "net")[0][2] if kids(p, "net") else "") for p in kids(f, "pad"))
        parts[ref] = (at[0], at[1], at[2] if len(at) > 2 else 0.0, kids(f, "layer")[0][1], pads)
    outline = {tuple(float(v) for v in kids(l, end)[0][1:3]) for l in kids(root, "gr_line")
               if kids(l, "layer")[0][1] == "Edge.Cuts" for end in ("start", "end")}
    zones = [(kids(z, "layer")[0][1], [c for p in kids(z, "polygon") for c in pts(p)], sum(shoelace(pts(p)) for p in kids(z, "filled_polygon")))
             for z in kids(root, "zone") if kids(z, "net_name") and kids(z, "net_name")[0][1] == "GND"]
    return parts, outline, zones


for gen, final in zip(args.pcb, args.final):
    name = os.path.basename(final)
    if not os.path.exists(gen) or not os.path.exists(final):
        err(f"board not found: {gen} or {final}")
        continue
    (a, outline, _), (b, outline_b, zones) = read_board(gen), read_board(final)
    bad = [f"parts differ: {sorted(set(a) ^ set(b))[:5]}"] if set(a) != set(b) else []
    for ref in sorted(set(a) & set(b)):
        (xa, ya, aa, la, pa), (xb, yb, ab, lb, pb) = a[ref], b[ref]
        if math.hypot(xa - xb, ya - yb) > 0.005 or abs((aa - ab + 180) % 360 - 180) > 0.01 or la != lb:
            bad.append(f"{ref} moved")
        elif pa != pb:
            bad.append(f"{ref} has other pad nets")
    near = lambda p, pts: any(math.dist(p, q) < 0.005 for q in pts)
    same = lambda p, q: all(near(v, q) for v in p) and all(near(v, p) for v in q)
    if not same(outline, outline_b):
        bad.append("board outline differs")
    if sorted(z[0] for z in zones) != ["B.Cu", "F.Cu", "In1.Cu"]:
        bad.append(f"GND zones on {sorted(z[0] for z in zones)}, expected F.Cu, In1.Cu and B.Cu")
    for layer, corners, area in zones:
        if not same(corners, outline):
            bad.append(f"GND zone on {layer} does not follow the board outline")
        elif area < 1000:      # mm2; the boards are over 18000
            bad.append(f"GND zone on {layer} has {area:.0f} mm2 of copper")
    if bad:
        err(f"{name}: {len(bad)} differences from {os.path.basename(gen)} or its GND zones, first: {'; '.join(bad[:3])}")
    else:
        info(f"{name}: parts, nets and outline match {os.path.basename(gen)}, GND zones filled on 3 layers")

# matrix cells in keys_kicad.csv are per-half (rows 0-5 in both halves);
# the firmware offsets the right half by 6 rows. Left half has cols 0-6
# (MCP23017), right half cols 0-8 (RP2040).
for k in keys:
    r, c = int(k["row"]), int(k["col"])
    if not 0 <= r <= 5:
        err(f"{k['ref']}: matrix row {r} outside 0-5")
    if k["half"] == "L" and not 0 <= c <= 6:
        err(f"{k['ref']}: left-half matrix col {c} outside 0-6")
    if k["half"] == "R" and not 0 <= c <= 8:
        err(f"{k['ref']}: right-half matrix col {c} outside 0-8")

# ---- BOM -----------------------------------------------------------------------
if not os.path.exists(args.bom):
    err(f"BOM not found: {args.bom}")
else:
    bom = list(csv.DictReader(open(args.bom)))
    total = sum(int(row["qty"]) for row in bom)
    info(f"bom.csv: {len(bom)} lines, {total} parts")
    for row in bom:
        refs = row.get("refs", "")
        note = row.get("note", "").lower()
        is_testpad = refs.startswith("TP") or "no part" in note
        if not row.get("lcsc") and not is_testpad:
            err(f"BOM line {row.get('value')} ({refs}) has no LCSC number")

# ---- QMK files -----------------------------------------------------------------
kb_json = os.path.join(args.qmk, "keyboard.json")
kb, layout_keys = None, []
if not os.path.exists(kb_json):
    err(f"keyboard.json not found: {kb_json}")
else:
    kb = json.load(open(kb_json))
    layout_keys = kb["layouts"]["LAYOUT"]["layout"]
    if len(layout_keys) != 88:
        err(f"keyboard.json LAYOUT has {len(layout_keys)} keys, expected 88")
    else:
        info(f"keyboard.json LAYOUT has {len(layout_keys)} keys")
        # every key of the CSV must appear once, with the global matrix cell
        # (right half shifted down by 6 rows). Labels are unique within a half
        # (Shift, Ctrl, Win, Alt and Space exist on both halves), so join on
        # (label, half); the half follows from the matrix row (rows 6-11 = right).
        by_label_half = {(k["label"], k["half"]): k for k in keys}
        bad = []
        for e in layout_keys:
            half = "L" if e["matrix"][0] <= 5 else "R"
            k = by_label_half.get((e["label"], half))
            if k is None:
                bad.append(f"'{e['label']}' ({half}) not in keys_kicad.csv")
            elif e["matrix"] != [int(k["row"]) + (0 if half == "L" else 6), int(k["col"])]:
                bad.append(f"'{e['label']}' ({half}): matrix {e['matrix']} != ({k['row']}+{0 if half == 'L' else 6}, {k['col']})")
        if bad:
            err(f"keyboard.json LAYOUT differs from keys_kicad.csv in {len(bad)} keys, first: {bad[0]}")
        else:
            info("keyboard.json LAYOUT matches keys_kicad.csv (every key, global matrix cell)")
    if kb["matrix_size"]["rows"] != 12:
        err(f"matrix rows = {kb['matrix_size']['rows']}, expected 12")
    if kb["matrix_size"]["cols"] != 9:
        err(f"matrix cols = {kb['matrix_size']['cols']}, expected 9")

led_c = os.path.join(args.qmk, "ergo_tkl.c")
if not os.path.exists(led_c):
    err(f"ergo_tkl.c not found: {led_c}")
else:
    led_entries = len(re.findall(r"\{[01]\s*,\s*SW\d+_CS\d+\}", open(led_c).read()))
    if led_entries != 88:
        err(f"ergo_tkl.c has {led_entries} LED entries, expected 88")
    else:
        info(f"ergo_tkl.c has {led_entries} LED entries")

# ---- led_map.csv <-> keys_kicad.csv <-> ergo_tkl.c LED table -------------------
led_map_path = os.path.join(args.qmk, "led_map.csv")
if not os.path.exists(led_map_path):
    err("led_map.csv not found")
else:
    led_map = list(csv.DictReader(open(led_map_path)))
    if len(led_map) != 88:
        err(f"led_map.csv has {len(led_map)} rows, expected 88")
    else:
        # led_map order is the LAYOUT order (physical row band, left half then right);
        # join with the CSV by ref, not by position
        by_ref = {k["ref"]: k for k in keys}
        bad = []
        for m in led_map:
            k = by_ref.get(m["ref"])
            if k is None:
                bad.append(f"{m['ref']} not in keys_kicad.csv")
                continue
            if (m["label"], m["half"]) != (k["label"], k["half"]):
                bad.append(f"{m['ref']}: {m['label']}/{m['half']} != {k['label']}/{k['half']}")
            elif (int(m["matrix_row"]), int(m["matrix_col"])) != (int(k["row"]) + (0 if k["half"] == "L" else 6), int(k["col"])):
                bad.append(f"{m['ref']}: matrix ({m['matrix_row']}, {m['matrix_col']}) wrong")
            elif (int(m["driver"]), int(m["sw"]), int(m["cs"])) != (0 if k["half"] == "L" else 1, int(k["led_sw"]), int(k["led_cs"])):
                bad.append(f"{m['ref']}: driver/sw/cs ({m['driver']}, {m['sw']}, {m['cs']}) wrong")
        if bad:
            err(f"led_map.csv differs from keys_kicad.csv in {len(bad)} rows, first: {bad[0]}")
        else:
            info("led_map.csv matches keys_kicad.csv (ref, label, half, matrix cell, driver, sw/cs)")

        # LED index = LAYOUT index: the two files must agree on the order
        if kb is not None and len(layout_keys) == len(led_map):
            bad_order = [m["led"] for m, e in zip(led_map, layout_keys) if e["label"] != m["label"]]
            if bad_order:
                err(f"led_map.csv order differs from keyboard.json LAYOUT at {len(bad_order)} LED indices, first: {bad_order[0]}")
            else:
                info("led_map.csv order matches keyboard.json LAYOUT (LED index = LAYOUT index)")

    # the generated LED table must agree with led_map.csv, entry by entry
    # (gen_qmk.py writes a trailing backslash as 'Backslash' in the comment)
    CNAME = {"\\": "Backslash"}
    led_re = re.compile(r"\{\s*(\d+),\s*SW(\d+)_CS(\d+)\s*\},\s*//\s*(\d+)\s+(SW\d+)\s+(.+?)\s*$", re.M)
    table = led_re.findall(open(led_c).read()) if os.path.exists(led_c) else []
    if len(table) != len(led_map):
        err(f"ergo_tkl.c LED table has {len(table)} commented entries, expected {len(led_map)}")
    else:
        bad = []
        for m, (drv, sw, cs, idx, ref, label) in zip(led_map, table):
            want = CNAME.get(m["label"], m["label"])
            if (drv, sw, cs, idx, ref) != (m["driver"], m["sw"], m["cs"], m["led"], m["ref"]) or label != want:
                bad.append(f"LED {idx}: {drv}/SW{sw}_CS{cs} {ref} '{label}' != led_map {m['driver']}/SW{m['sw']}_CS{m['cs']} {m['ref']} '{want}'")
        if bad:
            err(f"ergo_tkl.c LED table differs from led_map.csv in {len(bad)} entries, first: {bad[0]}")
        else:
            info("ergo_tkl.c LED table matches led_map.csv entry by entry")

for km in ("default", "vial", "test"):
    km_c = os.path.join(args.qmk, "keymaps", km, "keymap.c")
    if not os.path.exists(km_c):
        err(f"keymap missing: {km_c}")
    else:
        info(f"keymap {km} present")

test_rules = os.path.join(args.qmk, "keymaps", "test", "rules.mk")
if os.path.exists(test_rules) and "CONSOLE_ENABLE = yes" in open(test_rules).read():
    info("test keymap has CONSOLE_ENABLE")
else:
    err("test keymap missing CONSOLE_ENABLE")

vial_json = os.path.join(args.qmk, "keymaps", "vial", "vial.json")
if os.path.exists(vial_json):
    vial = json.load(open(vial_json))
    keymap = vial.get("layouts", {}).get("keymap", [])
    n_vial_keys = len(keymap)
    if n_vial_keys != 88:
        err(f"vial.json has {n_vial_keys} keys, expected 88")
    else:
        info(f"vial.json has {n_vial_keys} keys")

# ---- summary -------------------------------------------------------------------
if errors:
    print(f"\n{errors} error(s) found", file=sys.stderr)
    sys.exit(1)
print("\nAll smoke tests passed.")
