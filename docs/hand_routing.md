# Routing guide

How the boards get their tracks, and how to fix or change something by hand.

Both `_final` boards have 0 DRC violations and 0 unconnected
items at every severity. No hand routing was needed:

| Step | Left | Right |
| --- | --- | --- |
| Freerouting passes | 3 | 7 |
| Open after Freerouting | 14 | 20 |
| Open after `finish_routes` | 0 | 0 |
| DRC violations | 0 | 0 |

1. `gen_kicad.py` places the parts and lays the locked USB-C pair joins.
2. Freerouting lays most of the tracks (`route_board.py export` and `import`).
3. `finish_routes` closes what is left. It may rip up tracks that are in the way and
   route them again.

[README.md](../README.md), "Check and route the boards", has the commands.

## Before you start

### Work on a copy

`scripts/route_board.py import` rewrites `out/ergo_tkl_<half>_routed.kicad_pcb`
every time it runs. Route by hand on
`out/ergo_tkl_<half>_final.kicad_pcb`, which only `finish_routes.py load` rewrites (and
only when you run it). Commit the board first, so you can go back. To start again from
the plain Freerouting result (this overwrites the `_final` boards):

```bash
for h in left right; do
  cp out/ergo_tkl_${h}_routed.kicad_pcb out/ergo_tkl_${h}_final.kicad_pcb
  cp out/ergo_tkl_${h}_routed.kicad_pro out/ergo_tkl_${h}_final.kicad_pro
done
```

Keep the `.kicad_pro` next to the board with the same name: it holds the design
rules (JLCPCB limits) and net classes. Without it KiCad uses its own defaults.

Open a board with `pcbnew out/ergo_tkl_right_final.kicad_pcb`.

The boards are KiCad 8 files. KiCad 9 opens them, but saves them as KiCad 9
files, which the `kicad/kicad:8.0` container can no longer read. If you route
in KiCad 9, run the command-line DRC at the end with `kicad/kicad:9.0`.

Any later change in `scripts/gen_kicad.py` that moves parts makes the `_final`
boards out of date: route by hand only once the placement is settled.

### Know the board

- **Every part is on the back (B.Cu).** Use View → Flip Board View to look at
  the board from the back, as you will see it when assembling.
- **Layers:** F.Cu, In2.Cu and B.Cu carry signals. In1.Cu (named In1.GND) is a
  solid GND plane: never route on it. A GND pin connects to the plane with a
  via next to the pin.
- **Track widths** (pick with `W` and `Shift`+`W` while routing, or from the
  width list in the top toolbar):

  | Width | Use |
  | --- | --- |
  | 0.127 mm | Between and out of the 0.4 mm-pitch chip pins (U1, U3, U4), first 0.5–1 mm only |
  | 0.15 mm | Fan-out near the chips when 0.127 is not needed |
  | 0.2 mm | Signals (net class default) |
  | 0.25 mm | USB, +5V, +3V3, +1V1 |

  Clearance is 0.15 mm everywhere. A 0.2 mm track does not fit between two
  pins of a 0.4 mm-pitch chip: leave each pin straight out, away from the
  chip, before you turn.
- **Vias:** 0.6 mm pad, 0.3 mm drill (the default). Vias are 0.6 mm wide and
  the pins are 0.4 mm apart, so stagger the vias of neighbouring pins in two or
  three rows. The chips have a part-free ring for this (2.5 mm round U3/U4).

### Find each connection

1. Inspect → Design Rules Checker → **Run DRC**.
2. Open the **Unconnected Items** tab. Click an item: KiCad zooms to it and
   draws the missing connection as a thin line (the ratsnest).
3. Keep the dialog open while you route; run it again to refresh the list.

Many items read "Track [net] ... / Pad n of Ux": the router got the line most
of the way and stopped short. You only route the last piece, from the end of
the existing track to the pad.

### Keys you need

| Key | Action |
| --- | --- |
| `X` | Route a track from the pad or track end under the cursor |
| `V` | While routing: drop a via and carry on on the other layer of the layer pair |
| `/` | While routing: flip the corner (45° first or straight first) |
| `W` / `Shift`+`W` | While routing: next / previous track width |
| `Backspace` | While routing: undo the last segment |
| `Esc` | Stop routing |
| `D` | Drag a track segment, keeping its neighbours attached |
| `Delete` | Delete the selected segment |
| `` ` `` (backtick) | Highlight the net under the cursor; again to clear |
| `PgUp` / `PgDn` | Switch to F.Cu / B.Cu |
| `B` | Refill all zones |

Set the layer pair to **B.Cu / In2.Cu** (Route → Set Layer Pair) so `V` takes
you between the two layers you use most. In Route → Interactive Router
Settings, **Shove** mode lets a new track push the existing ones aside, which
helps in the crowded areas near the chips.

## Tracks added by script on the right board

Five short GND tracks follow after `finish_routes`. Two widen a narrow joint next to R2; the
other three give a ground pad a second connection to the copper pour, as KiCad's
thermal-relief rule asks:

```bash
add="$K python3 scripts/finish_routes.py track out/ergo_tkl_right_final.kicad_pcb GND"
$add F.Cu 325.425 173.0 325.975 172.45 0.25        # U1 thermal via
$add B.Cu 358.603 152.6553 358.603 153.282 0.5     # joint at R2
$add B.Cu 358.0124 153.1976 358.603 153.1976 0.4   # joint at R2
$add B.Cu 335.22 167.0 334.3 167.0 0.25            # U7 pad 4
$add B.Cu 320.787 172.42 320.787 171.6 0.25        # C9 pad 2
```

`$K` is the KiCad container command from the README. A new routing run needs its own set:
run DRC and look at what it reports.

## Good to know

### Do not move: the USB-C pair joins

Each USB-C receptacle (J1 to the computer, J2 and J3 the link ports) has its pads in
the order **B7 (D−), A6 (D+), A7 (D−), B6 (D+)**, so the two pairs cross.
`gen_kicad.py` pre-routes them, locked: B7 and A7 each go back to a via, and the two
vias are joined on In2.Cu; A6 runs on B.Cu back round the A7 via to B6. Leave these
tracks and vias alone (KiCad shows them as locked).

### Every other pin

The rows and columns use every other pin of the RP2040 and of the LED drivers where
there are enough pins (`LED_CS`, `ROW_GPIO` and `COL_GPIO` in `gen_kicad.py`). Vias are
0.6 mm wide and the pins 0.4 mm apart: on neighbouring pins the lines block each other.
If you change these lists, change `matrix.c` too; `make test` compares them.

### Narrow necks in the GND planes

DRC reports a neck under 0.127 mm as "connection width", sometimes at the first corner
of the zone instead of at the neck. To find it, shrink the filled plane by just under and
just over half the reported width (pcbnew's `SHAPE_POLY_SET.Deflate`): the piece that
splits off between the two shows where it is. Then keep the fill out of that spot with
a small rule area: Place → Add Rule Area, tick only the zone-fill keep-out, only that
layer, then press `B`.

## Finish and check

`make test` fails when a GND zone of a `_final` board is empty or a part, net or the
outline differs from the generated board.

1. Press `B` to refill every zone (the GND pour on F.Cu and B.Cu and the
   In1.GND plane).
2. Run DRC: aim for **0 violations and 0 unconnected items**. Fix anything new
   your tracks caused, then refill and run it again.
3. Save.
4. Check from the command line, so the result does not depend on your KiCad
   settings:

   ```bash
   for h in left right; do
     docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $PWD:/w -w /w kicad/kicad:8.0 \
       kicad-cli pcb drc -o out/drc_${h}_final.rpt out/ergo_tkl_${h}_final.kicad_pcb
   done
   ```

5. Look at the board in 3D (View → 3D Viewer, or `Alt`+`3`): every part on
   the back, nothing on the switch side except the switch and stabiliser holes.

Then export the Gerbers and drill files for JLCPCB from the `_final` boards
(File → Fabrication Outputs), without the auxiliary origin, so they match
`out/jlc_cpl_<half>.csv`. Check the part rotations in JLCPCB's placement
preview before you order.
