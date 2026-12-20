#!/usr/bin/env python3
# Copyright 2026 Evaggelos Balaskas
# SPDX-License-Identifier: GPL-2.0-or-later
"""Autorouting with Freerouting, around KiCad 8's pcbnew module.

The keyboard is split: one PCB per half, out/ergo_tkl_left.kicad_pcb and
out/ergo_tkl_right.kicad_pcb. gen_kicad.py rewrites them on every run, so the
routed boards are separate files, out/ergo_tkl_<half>_routed.kicad_pcb.

Steps (pcbnew is in the kicad/kicad:8.0 image, Freerouting needs Java 25):
  route_board.py export   out/ergo_tkl_<half>.kicad_pcb -> out/route/ergo_tkl_<half>.dsn
  (Freerouting, per half) out/route/ergo_tkl_<half>.dsn -> out/route/ergo_tkl_<half>.ses
  route_board.py import   board + SES -> out/ergo_tkl_<half>_routed.kicad_pcb, with a
                          GND pour on both layers, filled
  route_board.py pour     new GND pours on the finished boards (--suffix, default final),
                          everything else stays
Then run kicad-cli pcb drc on the routed boards. See README.md for the commands.
"""
import argparse, json, os, re, shutil, sys
import pcbnew

ZONE_CLEARANCE = 0.25    # GND pour to other copper
ZONE_MIN_WIDTH = 0.25
ZONE_THERMAL = 0.3       # thermal relief gap and spoke width, as in the In1 plane
EDGE_CLEARANCE = 0.3     # min_copper_edge_clearance in ergo_tkl.kicad_pro
HALVES = ("left", "right")


def load(path):
    board = pcbnew.LoadBoard(path)
    if board is None:
        sys.exit(f"cannot load {path}")
    return board


def outlines(board):
    """Board outline polygons (one per half) from Edge.Cuts, as lists of (x, y) corners in
    KiCad units. Copied out: Outline(i) points into polys, which is freed on return."""
    polys = pcbnew.SHAPE_POLY_SET()
    if not board.GetBoardPolygonOutlines(polys):
        sys.exit("Edge.Cuts outline is not closed")
    chains = [polys.Outline(i) for i in range(polys.OutlineCount())]
    return [[(int(c.CPoint(i).x), int(c.CPoint(i).y)) for i in range(c.PointCount())] for c in chains]


def offset_polygon(pts, d):
    """Miter offset of a simple polygon: d > 0 grows it, d < 0 shrinks it."""
    n = len(pts)
    area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
    s = 1 if area > 0 else -1            # CCW: outward normal of edge (dx, dy) is (dy, -dx)
    out = []
    for i in range(n):
        (ax, ay), (bx, by), (cx, cy) = pts[i - 1], pts[i], pts[(i + 1) % n]
        def normal(x0, y0, x1, y1):
            dx, dy = x1 - x0, y1 - y0; L = (dx * dx + dy * dy) ** 0.5
            return (s * dy / L, -s * dx / L)
        n1, n2 = normal(ax, ay, bx, by), normal(bx, by, cx, cy)
        k = 1 + n1[0] * n2[0] + n1[1] * n2[1]
        out.append((bx + d * (n1[0] + n2[0]) / k, by + d * (n1[1] + n2[1]) / k))
    return out


def any_angle_dsn(path):
    """Let Freerouting lay tracks at any angle (--any-angle). Its default is 45 degree
    steps. Any-angle routing is far slower (a pass took over 30 minutes instead of 2-4
    on the left half), so the chips are placed square to the board instead
    (gen_kicad.py SQUARE_PARTS) and 45 degrees is the default."""
    text = open(path).read()
    if "(snap_angle" not in text:
        text = text.replace("(structure", "(structure\n    (snap_angle none)", 1)
        open(path, "w").write(text)


def edge_margin_dsn(path, extra_um):
    """Freerouting keeps only its normal clearance from the board outline and from
    keepouts; KiCad wants EDGE_CLEARANCE from Edge.Cuts. Shrink the boundary and grow
    the keepouts (the LED cutouts) by the difference."""
    text = open(path).read()
    def nums(body):
        v = [float(x) for x in body.split()]
        pts = list(zip(v[0::2], v[1::2]))
        return pts[:-1] if pts[0] == pts[-1] else pts
    def fmt(pts):
        pts = pts + [pts[0]]
        return "  " + "  ".join(f"{x:.0f} {y:.0f}" for x, y in pts)
    n_b, n_k = 0, 0
    def sub_b(m):
        nonlocal n_b; n_b += 1
        return m.group(1) + fmt(offset_polygon(nums(m.group(2)), -extra_um)) + ")"
    def sub_k(m):
        nonlocal n_k; n_k += 1
        return m.group(1) + fmt(offset_polygon(nums(m.group(2)), extra_um)) + ")"
    text = re.sub(r'(\(boundary\s*\(path pcb 0)([-\d.\s]+)\)', sub_b, text)
    text = re.sub(r'(\(keepout "[^"]*" \(polygon signal 0)([-\d.\s]+)\)', sub_k, text)
    open(path, "w").write(text)
    return n_b, n_k


def clean_tracks(board):
    """Freerouting necks tracks down to fit fine-pitch pads (0.12 mm at the 0.4 mm
    QFN), below the board's minimum track width, and can leave zero-length stubs
    and short zigzags that lie wholly inside a pad of their own net (they add
    nothing to the connection but can sit closer than the clearance to the next
    pin's track). Widen the narrow ones to the minimum (still inside the pad
    width) and drop the stubs and the in-pad pieces."""
    min_w = board.GetDesignSettings().m_TrackMinWidth
    pads = {}
    for fp in board.GetFootprints():
        for p in fp.Pads():
            pads.setdefault(p.GetNetCode(), []).append(p)
    widened = removed = 0
    for t in list(board.GetTracks()):
        if t.Type() != pcbnew.PCB_TRACE_T:
            continue
        if t.GetStart() == t.GetEnd() or any(
                p.IsOnLayer(t.GetLayer()) and p.HitTest(t.GetStart()) and p.HitTest(t.GetEnd())
                for p in pads.get(t.GetNetCode(), ())):
            board.Delete(t); removed += 1      # Remove() leaves the track list unusable in KiCad 8
        elif t.GetWidth() < min_w:
            t.SetWidth(min_w); widened += 1
    return widened, removed


def add_gnd_zones(board):
    gnd = board.FindNet("GND")
    if gnd is None:
        sys.exit("no GND net")
    n = 0
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        for chain in outlines(board):
            z = pcbnew.ZONE(board)
            z.SetLayer(layer)
            z.SetNet(gnd)
            z.SetLocalClearance(pcbnew.FromMM(ZONE_CLEARANCE))
            z.SetMinThickness(pcbnew.FromMM(ZONE_MIN_WIDTH))
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            z.SetAssignedPriority(0)
            z.SetThermalReliefGap(pcbnew.FromMM(ZONE_THERMAL))
            z.SetThermalReliefSpokeWidth(pcbnew.FromMM(ZONE_THERMAL))
            for x, y in chain:
                z.AppendCorner(pcbnew.VECTOR2I(x, y), -1)
            board.Add(z)
            n += 1
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    for z in board.Zones():
        if z.GetNetCode() == gnd.GetNetCode() and z.CalculateFilledArea() < 1000e12:     # nm2: 1000 mm2
            sys.exit(f"GND zone on {board.GetLayerName(z.GetLayer())} is empty")
    return n


def pour(path):
    """Replace the F.Cu and B.Cu GND zones of a routed board by new ones and fill every
    zone. Tracks, parts, the In1 plane and rule areas stay as they are."""
    board = load(path)
    for z in list(board.Zones()):
        if z.GetNetname() == "GND" and z.GetLayer() in (pcbnew.F_Cu, pcbnew.B_Cu):
            board.Delete(z)
    n = add_gnd_zones(board)
    board.Save(path)
    print(f"{path}: {n} GND zones poured again")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["export", "import", "pour"])
    ap.add_argument("--suffix", default="final", help="pour: which boards, ergo_tkl_<half>_<suffix>.kicad_pcb")
    ap.add_argument("--board-dir", default="out", help="folder of ergo_tkl_<half>.kicad_pcb (and .kicad_pro)")
    ap.add_argument("--dir", default="out/route", help="DSN/SES folder")
    ap.add_argument("--halves", nargs="+", default=list(HALVES), choices=HALVES)
    ap.add_argument("--any-angle", action="store_true", help="export with (snap_angle none): any track angle, much slower")
    a = ap.parse_args()

    for h in a.halves:
        if a.step == "pour":
            pour(os.path.join(a.board_dir, f"ergo_tkl_{h}_{a.suffix}.kicad_pcb"))
            continue
        pcb = os.path.join(a.board_dir, f"ergo_tkl_{h}.kicad_pcb")
        pro = os.path.splitext(pcb)[0] + ".kicad_pro"
        dsn, ses = (os.path.join(a.dir, f"ergo_tkl_{h}.{ext}") for ext in ("dsn", "ses"))
        if a.step == "export":
            os.makedirs(a.dir, exist_ok=True)
            board = load(pcb)                  # loads the .kicad_pro next to it (rules, net classes)
            if len(outlines(board)) != 1:
                sys.exit(f"{pcb}: expected one board outline")
            if not pcbnew.ExportSpecctraDSN(board, dsn):
                sys.exit(f"DSN export failed: {pcb}")
            clearance = min(c["clearance"] for c in json.load(open(pro))["net_settings"]["classes"])
            extra = (EDGE_CLEARANCE - clearance) * 1000.0                       # mm -> um (DSN unit)
            nb, nk = edge_margin_dsn(dsn, extra)
            if a.any_angle:
                any_angle_dsn(dsn)
            if nb != 1:
                sys.exit(f"{dsn}: expected one boundary, found {nb}")
            print(f"wrote {dsn}: {len(board.GetFootprints())} footprints, "
                  f"outline and {nk} cutouts moved {extra:.0f} um for the edge clearance")
        else:
            if not os.path.exists(ses):
                sys.exit(f"{ses} not found: Freerouting writes it only when its run ends")
            out = os.path.join(a.board_dir, f"ergo_tkl_{h}_routed.kicad_pcb")
            shutil.copyfile(pcb, out)          # the generated board stays untouched
            shutil.copyfile(pro, os.path.splitext(out)[0] + ".kicad_pro")
            board = load(out)
            if not pcbnew.ImportSpecctraSES(board, ses):
                sys.exit(f"SES import failed: {ses}")
            widened, removed = clean_tracks(board)
            tracks = list(board.GetTracks())
            vias = sum(1 for t in tracks if t.Type() == pcbnew.PCB_VIA_T)
            zones = add_gnd_zones(board)
            board.Save(out)
            print(f"wrote {out}: {len(tracks) - vias} track segments, {vias} vias, {zones} GND zones; "
                  f"{widened} necked-down tracks widened to the minimum, {removed} zero-length or in-pad tracks removed")


if __name__ == "__main__":
    main()
