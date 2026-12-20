# Copyright 2026 Evaggelos Balaskas
# SPDX-License-Identifier: GPL-2.0-or-later
"""Read a KiCad .kicad_mod footprint and write it, mounted on the back, into a board.

Only what the board needs is kept: SMD pads (copper, mask, paste) and the
courtyard bounding box. A part on the back is seen mirrored from the front, so
pad x is negated and F.* layers become B.*.
"""
import math
import re


def parse_sexpr(text):
    tokens = re.findall(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+', text)
    stack = [[]]
    for t in tokens:
        if t == "(":
            stack.append([])
        elif t == ")":
            done = stack.pop()
            stack[-1].append(done)
        else:
            stack[-1].append(t[1:-1] if t.startswith('"') else t)
    return stack[0][0]


def _child(node, name):
    return next((c for c in node[1:] if isinstance(c, list) and c and c[0] == name), None)


def load(path):
    """Return {'pads': [...], 'courtyard': (x0, y0, x1, y1)} in front view."""
    root = parse_sexpr(open(path).read())
    pads, cy = [], []
    for c in root[1:]:
        if not isinstance(c, list) or not c:
            continue
        if c[0] == "pad":
            at, size = _child(c, "at"), _child(c, "size")
            rr = _child(c, "roundrect_rratio")
            dr = _child(c, "drill")
            drill = None
            if dr:
                v = [d for d in dr[1:] if not isinstance(d, list)]
                drill = ("oval", float(v[1]), float(v[2])) if v[0] == "oval" else ("circle", float(v[0]), float(v[0]))
            pads.append(dict(name=c[1], type=c[2], shape=c[3], x=float(at[1]), y=float(at[2]),
                             angle=float(at[3]) if len(at) > 3 else 0.0,
                             w=float(size[1]), h=float(size[2]), layers=_child(c, "layers")[1:],
                             rratio=float(rr[1]) if rr else None, drill=drill))
        elif c[0] in ("fp_line", "fp_rect", "fp_poly", "fp_circle") and _child(c, "layer") and _child(c, "layer")[1] == "F.CrtYd":
            if c[0] == "fp_circle":
                ce, en = _child(c, "center"), _child(c, "end")
                r = math.hypot(float(en[1]) - float(ce[1]), float(en[2]) - float(ce[2]))
                cy += [(float(ce[1]) - r, float(ce[2]) - r), (float(ce[1]) + r, float(ce[2]) + r)]
            for key in ("start", "end") if c[0] != "fp_circle" else ():
                p = _child(c, key)
                if p: cy.append((float(p[1]), float(p[2])))
            pts = _child(c, "pts")
            if pts: cy += [(float(p[1]), float(p[2])) for p in pts[1:]]
    xs, ys = [p[0] for p in cy], [p[1] for p in cy]
    return dict(pads=pads, courtyard=(min(xs), min(ys), max(xs), max(ys)))


def flip_layer(l):
    return "B." + l[2:] if l.startswith("F.") else l


def to_board(fx, fy, ka, x, y):
    """Footprint-local point to board coordinates (KiCad: angle CCW, y down)."""
    r = math.radians(ka)
    return fx + x * math.cos(r) + y * math.sin(r), fy - x * math.sin(r) + y * math.cos(r)


def back_footprint(fp, lib_id, ref, value, fx, fy, ka, nets, net_ids):
    """S-expression text of fp mounted on the back at (fx, fy), KiCad angle ka.
    nets maps pad number -> net name; net_ids maps net name -> id."""
    x0, y0, x1, y1 = fp["courtyard"]
    out = [f'  (footprint "{lib_id}" (layer "B.Cu") (at {fx:.3f} {fy:.3f} {ka:g})',
           f'    (fp_text reference "{ref}" (at 0 {y1 + 1:g} {ka:g}) (layer "B.Fab") (effects (font (size 0.8 0.8) (thickness 0.12)) (justify mirror)))',
           f'    (fp_text value "{value}" (at 0 0 {ka:g}) (layer "B.Fab") (effects (font (size 0.8 0.8) (thickness 0.12)) (justify mirror)))',
           f'    (fp_rect (start {-x1:g} {y0:g}) (end {-x0:g} {y1:g}) (stroke (width 0.05) (type solid)) (fill none) (layer "B.CrtYd"))']
    p1 = next((p for p in fp["pads"] if p["name"] == "1"), None)
    if p1 and len(fp["pads"]) > 3:                                  # pin-1 dot just outside pad 1
        mx = -p1["x"] + math.copysign(p1["w"] / 2 + 0.5, -p1["x"] or 1)
        out.append(f'    (fp_circle (center {mx:g} {p1["y"]:g}) (end {mx + 0.2:g} {p1["y"]:g}) (stroke (width 0.15) (type solid)) (fill solid) (layer "B.SilkS"))')
    for p in fp["pads"]:
        layers = " ".join(f'"{flip_layer(l)}"' for l in p["layers"])
        net = nets.get(p["name"]) if p["name"] else None
        net_sx = f' (net {net_ids[net]} "{net}")' if net else ""
        rr = f' (roundrect_rratio {p["rratio"]:g})' if p["rratio"] is not None else ""
        dr = ""
        if p["drill"]:
            kind, dw, dh = p["drill"]
            dr = f' (drill oval {dw:g} {dh:g})' if kind == "oval" else f' (drill {dw:g})'
        out.append(f'    (pad "{p["name"]}" {p["type"]} {p["shape"]} (at {-p["x"]:g} {p["y"]:g} {ka - p["angle"]:g}) '
                   f'(size {p["w"]:g} {p["h"]:g}){dr} (layers {layers}){rr}{net_sx})')
    out.append("  )")
    return "\n".join(out)


def holes_board(fp, fx, fy, ka):
    """Through holes (plated or not) as (x, y, radius) in board coordinates."""
    return [(*to_board(fx, fy, ka, -p["x"], p["y"]), max(p["drill"][1], p["drill"][2]) / 2)
            for p in fp["pads"] if p["drill"]]


def courtyard_board(fp, fx, fy, ka):
    x0, y0, x1, y1 = fp["courtyard"]
    return [to_board(fx, fy, ka, x, y) for x, y in [(-x1, y0), (-x0, y0), (-x0, y1), (-x1, y1)]]
