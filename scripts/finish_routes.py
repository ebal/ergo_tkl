#!/usr/bin/env python3
# Copyright 2026 Evaggelos Balaskas
# SPDX-License-Identifier: GPL-2.0-or-later
"""Feed finish_routes.cpp, the rip-up-and-reroute router for what Freerouting left open.

  finish_routes.py dump BOARD.kicad_pcb FILE            board -> plain text for the router
  finish_routes.py load BOARD.kicad_pcb FILE OUT.kicad_pcb   routes -> new board, zones refilled
  finish_routes.py track BOARD.kicad_pcb NET LAYER X1 Y1 X2 Y2 WIDTH   add one track by hand, zones refilled

Runs in the kicad/kicad:8.0 image (pcbnew). The .kicad_pro must sit next to the board.
All parts must be square to the board (0/90 deg), as gen_kicad.py places them.
Locked tracks and vias (the USB-C pair joins) are never touched.
"""
import json, math, os, shutil, sys
import pcbnew

LAYERS = [pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]
mm, iu = pcbnew.ToMM, pcbnew.FromMM


def dump(path, out):
    board = pcbnew.LoadBoard(path)
    pro = json.load(open(os.path.splitext(path)[0] + ".kicad_pro"))["net_settings"]
    width = {c["name"]: c["track_width"] for c in pro["classes"]}
    cls = {p["pattern"]: p["netclass"] for p in pro["netclass_patterns"]}
    lines = []
    for code, net in board.GetNetsByNetcode().items():
        if code:
            n = net.GetNetname()
            lines.append(f"N {code} {width[cls.get(n, 'Default')]} {int(n == 'GND')} {n}")
    polys = pcbnew.SHAPE_POLY_SET()
    assert board.GetBoardPolygonOutlines(polys)
    for i in range(polys.OutlineCount()):
        for ch in [polys.Outline(i)] + [polys.Hole(i, j) for j in range(polys.HoleCount(i))]:
            pts = [(mm(ch.CPoint(k).x), mm(ch.CPoint(k).y)) for k in range(ch.PointCount())]
            lines.append(f"O {len(pts)} " + " ".join(f"{x:.6f} {y:.6f}" for x, y in pts))
    for fp in board.GetFootprints():
        for p in fp.Pads():
            x, y = mm(p.GetPosition().x), mm(p.GetPosition().y)
            a = p.GetOrientation().AsDegrees() % 180
            assert min(a % 90, 90 - a % 90) < 0.01, f"{fp.GetReference()} is not square to the board"
            drill = mm(max(p.GetDrillSize().x, p.GetDrillSize().y)) / 2
            mask = sum(1 << i for i, l in enumerate(LAYERS) if p.IsOnLayer(l))
            w, h = mm(p.GetSize().x) / 2, mm(p.GetSize().y) / 2
            if abs(a - 90) < 1:
                w, h = h, w
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                lines.append(f"P -1 1 {x:.6f} {y:.6f} {drill} {drill} 7 {drill}")
            elif mask:
                net = p.GetNetCode() or 999999                    # unconnected pad: a net of its own
                lines.append(f"P {net} {int(p.GetShape() == pcbnew.PAD_SHAPE_CIRCLE)} {x:.6f} {y:.6f} {w} {h} {mask} {drill}")
    for t in board.GetTracks():
        a, b, k = t.GetStart(), t.GetEnd(), int(t.IsLocked())
        if t.Type() == pcbnew.PCB_VIA_T:
            lines.append(f"V {t.GetNetCode()} {mm(a.x):.6f} {mm(a.y):.6f} {k}")
        else:
            lines.append(f"T {t.GetNetCode()} {LAYERS.index(t.GetLayer())} {mm(a.x):.6f} {mm(a.y):.6f} "
                         f"{mm(b.x):.6f} {mm(b.y):.6f} {mm(t.GetWidth())} {k}")
    open(out, "w").write("\n".join(lines) + "\n")


def load(path, routes, out):
    shutil.copyfile(os.path.splitext(path)[0] + ".kicad_pro", os.path.splitext(out)[0] + ".kicad_pro")
    board = pcbnew.LoadBoard(path)
    for t in list(board.GetTracks()):
        if not t.IsLocked():
            board.Delete(t)
    nets = board.GetNetsByNetcode()
    for line in open(routes):
        f = line.split()
        if f[0] == "T":
            t = pcbnew.PCB_TRACK(board)
            t.SetLayer(LAYERS[int(f[2])])
            t.SetStart(pcbnew.VECTOR2I(iu(float(f[3])), iu(float(f[4]))))
            t.SetEnd(pcbnew.VECTOR2I(iu(float(f[5])), iu(float(f[6]))))
            t.SetWidth(iu(float(f[7])))
        else:
            t = pcbnew.PCB_VIA(board)
            t.SetPosition(pcbnew.VECTOR2I(iu(float(f[2])), iu(float(f[3]))))
            t.SetWidth(iu(0.6)); t.SetDrill(iu(0.3)); t.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        t.SetNet(nets[int(f[1])])
        board.Add(t)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(out)


def track(path, net, layer, x1, y1, x2, y2, width):
    board = pcbnew.LoadBoard(path)
    t = pcbnew.PCB_TRACK(board)
    t.SetLayer(board.GetLayerID(layer))
    t.SetStart(pcbnew.VECTOR2I(iu(float(x1)), iu(float(y1))))
    t.SetEnd(pcbnew.VECTOR2I(iu(float(x2)), iu(float(y2))))
    t.SetWidth(iu(float(width)))
    t.SetNet(board.FindNet(net))
    board.Add(t)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(path)


if __name__ == "__main__":
    if sys.argv[1:2] == ["dump"] and len(sys.argv) == 4:
        dump(*sys.argv[2:])
    elif sys.argv[1:2] == ["load"] and len(sys.argv) == 5:
        load(*sys.argv[2:])
    elif sys.argv[1:2] == ["track"] and len(sys.argv) == 10:
        track(*sys.argv[2:])
    else:
        sys.exit(__doc__)
