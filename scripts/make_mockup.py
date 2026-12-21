# Copyright 2026 Evaggelos Balaskas
# SPDX-License-Identifier: GPL-2.0-or-later
"""1:1 paper mockup of the keyboard: two A4 landscape pages, one half each.

Usage: python3 make_mockup.py OUT.pdf

Keys and case outline come from geom.py. Cut only the stepped inner edge: the
sheets then fit together (joined) or stand apart at any angle.
"""
import math
import sys

from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

import geom

P = geom.PITCH
PW, PH = landscape(A4)
PW_MM, PH_MM = PW / mm, PH / mm
TOP = 22.0                                  # page top to the case's back edge
MARGIN = 10.0                               # page edge to the cut line


def draw_page(c, g):
    left = g == "L"
    edge = geom.case_inner(g, 0.0)          # without the printing tolerance: paper needs none
    outer, Y0, Y1 = geom.case_outline(g, 0.0)[-1][0], edge[0][1], edge[-1][1]
    xs = [x for x, _ in edge]
    ox = PW_MM - MARGIN - max(xs) if left else MARGIN - min(xs)

    def pt(x, y):
        return (x + ox) * mm, (PH_MM - TOP + Y0 - y) * mm

    def line(pts):
        path = c.beginPath()
        path.moveTo(*pt(*pts[0]))
        for q in pts[1:]:
            path.lineTo(*pt(*q))
        c.drawPath(path)

    # case outline (grey) and cut line (dashed, to both page edges)
    assert 5 < outer + ox < PW_MM - 5, "half does not fit the page"
    c.setLineWidth(0.5)
    c.setStrokeGray(0.5)
    line([edge[0], (outer, Y0), (outer, Y1), edge[-1]])
    c.setStrokeGray(0)
    c.setLineWidth(0.8)
    c.setDash(4, 3)
    line([(edge[0][0], Y0 - TOP)] + edge + [(edge[-1][0], PH_MM - TOP + Y0)])
    c.setDash()

    for k in (k for k in geom.K if k["g"] == g):
        w, label = k["w"] * P, k["l"]
        c.saveState()
        c.translate(*pt((k["x"] + k["w"] / 2) * P, (k["y"] + 0.5) * P))
        c.setLineWidth(0.6)
        c.roundRect((-w / 2 + 0.5) * mm, (-P / 2 + 0.5) * mm, (w - 1) * mm, (P - 1) * mm, 1.2 * mm)
        c.setLineWidth(0.3)
        c.setStrokeGray(0.6)
        c.rect(-7 * mm, -7 * mm, 14 * mm, 14 * mm)
        size = 10 if len(label) <= 2 else 8
        c.setFont("Helvetica", size)
        c.drawCentredString(0, -size * 0.35, label)
        if label in ("F", "J"):
            c.setStrokeGray(0)
            c.setLineWidth(0.9)
            c.line(-2 * mm, -4 * mm, 2 * mm, -4 * mm)
        c.restoreState()

    # text, on the part of the sheet that is kept
    tx = 12 * mm if left else pt(edge[0][0] + 6, 0)[0]
    c.setFont("Helvetica-Bold", 11)
    c.drawString(tx, PH - 11 * mm, "Ergo TKL - layout v7 - %s half - page %d of 2" % (("LEFT", 1) if left else ("RIGHT", 2)))
    c.setFont("Helvetica", 8)
    c.drawString(tx, PH - 16 * mm, "Print at 100% / actual size, A4 landscape. Cut only along the dashed line and throw away the narrow strip.")

    # bottom strip: scale bar (outer side) and desk line (inner side)
    bx = 12 * mm if left else PW - 112 * mm
    by = 14 * mm
    c.setLineWidth(0.6)
    c.line(bx, by, bx + 100 * mm, by)
    for i in range(11):
        c.line(bx + i * 10 * mm, by, bx + i * 10 * mm, by + (3 if i % 5 == 0 else 1.8) * mm)
    c.drawString(bx, by + 5 * mm, "Scale check: this bar must measure exactly 100 mm")
    c.drawString(bx, by + 15 * mm, "Joined: push the two cut edges together, sheet tops level.")
    c.drawString(bx, by + 10.5 * mm, "Apart: turn each sheet until its desk line is parallel to the desk edge.")
    # with the half turned by geom.SPLAY this line lies parallel to the desk edge
    run = 80.0
    rise = run * math.tan(math.radians(geom.SPLAY))
    x0 = pt(edge[-1][0], 0)[0] / mm + (-run - 12 if left else 15)
    ya, yb = (8.0, 8.0 + rise) if left else (8.0 + rise, 8.0)
    assert 8.0 + rise < pt(0, Y1)[1] / mm - 2, "desk line reaches the case"
    c.setLineWidth(1.0)
    c.line(x0 * mm, ya * mm, (x0 + run) * mm, yb * mm)
    c.saveState()
    c.translate((x0 + run / 2) * mm, (8 + rise / 2) * mm)
    c.rotate(geom.SPLAY if left else -geom.SPLAY)
    c.drawCentredString(0, 1.5 * mm, "Desk line (%.1f\u00b0 per half, %.0f\u00b0 in total)" % (geom.SPLAY, 2 * geom.SPLAY))
    c.restoreState()
    c.showPage()


def main():
    out = sys.argv[1]
    c = canvas.Canvas(out, pagesize=landscape(A4), invariant=1)   # reproducible
    c.setTitle("Ergo TKL v7 - 1:1 paper mockup (A4)")
    for g in "LR":
        draw_page(c, g)
    c.save()
    print("saved", out, "- keys:", len(geom.K), "- gap between the inner keys when joined: %.1f mm" % sum(geom.INNER.values()))


if __name__ == "__main__":
    main()
