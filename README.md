# Ergo TKL v7

Ergo TKL v7 is a home-made ergonomic tenkeyless (80%, 88-key) mechanical keyboard
in the style of the [Microsoft Natural](https://en.wikipedia.org/wiki/Microsoft_Natural_keyboard):
two halves turned outwards into a V (about 17° per half) and tented. The halves
are separate pieces joined by a short cable. Their stepped inner edges fit
together and hold with magnets, so the keyboard also works in one piece. It uses
Cherry MX RGB Brown switches in hot-swap sockets, per-key backlight and an
RP2040 running [QMK](https://qmk.fm/)/[Vial](https://get.vial.today/).
This repository holds the Python scripts that compute the key geometry and
generate a 1:1 paper mockup, the KiCad boards, the case and the QMK/Vial firmware
from it.

> **Status:** work in progress. The layout is fixed. Each half has its own
> 4-layer KiCad board with every part placed and fully routed
> (`out/ergo_tkl_<half>_final.kicad_pcb`: 0 DRC violations, 0 unconnected), not
> ordered yet. The QMK and Vial firmware builds but
> has not run on hardware yet.

> **New to keyboards?** Read the step-by-step
> [beginner's build guide](docs/BUILD_GUIDE.md): no electronics or
> programming needed.

![Ergo TKL v7 layout: 17.1° per half, 34° total, with palm rests](docs/images/tkl_layout_v7_wide.png)

| Apart | In one piece |
| --- | --- |
| ![Render: the halves apart](docs/images/v7_3d.png) | ![Render: the halves joined](docs/images/v7_joined.png) |

### Concept image

This picture shows the idea, not a finished keyboard: none has been built yet, and
small details such as the corners and the cables differ from the design files.

![Concept image: the two halves apart on a desk, joined by the link cable](docs/images/split_keyboard_v7.jpeg)

## Design

### Layout

- QWERTY TKL, 88 keys.
- Left half (40 keys): Esc, F1–F6, a column with Home, PgUp, PgDn, End, and the
  keys up to `5`, `T`, `G`, `B`. Bottom row: Ctrl 1.25U, Fn 1U, Alt 1.25U, Win 1.25U,
  Space 2U.
- Right half (48 keys): F7–F12, PrSc, ScLk, Pause, the keys from `6`, `Y`, `H`, `N`,
  Del and Ins, and the arrows. Bottom row: Space 2U, Menu 1U, Alt 1.25U, Ctrl 1.25U.
  Right Shift is 1.75U.
- Fn (or Pause held down) opens the second layer: backlight, firmware update mode,
  and the swap of the left Alt and Win keys for Windows or Mac order. See the
  [firmware readme](firmware/ergo_tkl/readme.md).

### Geometry

All geometry lives in [`scripts/geom.py`](scripts/geom.py): the keys, the split line,
the outlines of the boards and cases, the feet, magnets and connectors.

- Both halves share one grid, the one of the joined keyboard, with a 19.05 mm key
  pitch. The rows are level in the files. The angle of each half (17.1° in the
  reference position) is set on the desk.
- The split line runs in square steps between `5`|`6`, `T`|`Y`, `G`|`H`, `B`|`N` and the
  two Space keys. The case ends 3.5 mm beyond the inner keys, so the joined
  halves have 7 mm between them, with 0.15 mm of play per half.
- The case is 14.5 mm deep behind the F-row (for the USB-C receptacles) and 13 mm
  in front of the bottom row (for the feet).
- Boards: 165.6 × 138.3 mm left, 199.0 × 138.3 mm right. Cases: 176 × 151 mm and
  209 × 151 mm.

### Hardware

| Part | Choice |
| --- | --- |
| Switches | Cherry MX RGB Brown (full height, transparent housing) |
| Sockets | Kailh MX hot-swap (CPG151101S11) |
| Controller | RP2040 on the right half, QMK/Vial |
| USB | USB-C on the back edge of the right half, between F9 and F10 |
| Link | One USB-C receptacle on the back edge of each half, next to its inner top corner, joined by a USB-C cable used as a 4-wire I2C link (5 V, GND, SDA, SCL) |
| Left half I/O | MCP23017 I/O expander on I2C for the left key matrix |
| Backlight | Lite-On LTW-C230DS white reverse-mount 1206 LED per key, one IS31FL3733 per half |
| Diodes | 1N4148W |
| PCBs | One board per half, four layers: signal, GND plane, signal, signal (all parts on the back) |
| Plate | FR4, aluminium or steel |
| Case | 3D printed, one per half, stepped inner edges with magnets, M6 threaded feet for any tent angle, bolted palm rests with a tray for a cushion, 1.5 mm plate screwed to the walls |

### PCB footprints

[`scripts/gen_kicad.py`](scripts/gen_kicad.py) places three footprints per key:
the switch (`ErgoTKL:SW_MX_Hotswap_Kailh_<width>u`, SW1–SW88), its matrix diode
(`ErgoTKL:D_SOD-123`, D1–D88) and its LED (`ErgoTKL:LED_1206_ReverseMount`,
LED1–LED88). Every part sits on the back (B.Cu), so the board needs assembly on
one side only. Measured from the switch centre in front view:

![KiCad board preview: socket, LED and diode pads, holes, key cells and board outlines](out/kicad_preview.png)

| Feature | Position (mm) | Size (mm) |
| --- | --- | --- |
| Centre post hole | 0, 0 | Ø4.0 |
| PCB-mount peg holes | ±5.08, 0 | Ø1.75 |
| Switch pin holes | −3.81, −2.54 and 2.54, −5.08 | Ø3.0 |
| Socket pads (B.Cu) | −7.085, −2.54 and 5.842, −5.08 | 2.55 × 2.5 |
| Stabiliser holes (2–2.75U) | ±11.938, −6.985 / +8.255 | Ø3.05 / Ø4.0 |
| LED cutout (Edge.Cuts, corner r 0.5) | 0, +5.08 | 2.1 × 2.3 |
| LED pads (B.Cu), 1 = K, 2 = A | ±1.95, +5.08 | 1.2 × 1.6 |
| Diode pads (B.Cu), 1 = K, 2 = A | ±1.65, +7.4 | 0.9 × 1.2 |

The diodes of `6`, `H` and `B` sit 3 mm further from the inner edge. The right Space has
no small stabiliser hole on its inner side, because it would break out of the board
edge: use plate-mount stabilisers, which do not need it.

The switches follow the Cherry datasheet orientation: pins to the north, LED
window to the south. Set `SWITCH_FLIP = True` in `gen_kicad.py` to turn them all
180°; the LED and diode move with the switch.

The LED footprint follows the "Suggest Soldering Pad Dimensions" drawing in the
Lite-On LTW-C230DS datasheet (DS22-2007-0232, revision B): a 2.1 × 2.3 mm cutout
for the lens, with pads 5.1 mm across the outside and 1.6 mm tall. In the
datasheet the pads touch the cutout. Here their inner edge stays 0.3 mm from it,
the JLCPCB minimum between copper and a milled edge, so each pad still covers
half of the 0.5 mm terminal and the whole solder fillet. The lens (1.5 × 1.6 mm)
clears the rounded corners of the cutout by 0.25 mm. If you pick another LED,
change `LED_HOLE`, `LED_EDGE_GAP` and the 5.1 mm outer size in `gen_kicad.py`.

### Chips

All chips sit on the back, in the free strip between the F-row and the number row
(about 12 mm high), so the board still needs assembly on one side only.
`gen_kicad.py` stops with an error if a chip comes closer than 0.25 mm to any
socket, LED, diode or hole. Each chip moves to the nearest free spot of its target. The
LED drivers keep a 2.5 mm part-free ring for their fan-out vias, and each of
their capacitors sits next to its own supply pin, away from the three sides the
LED lines leave from. The RP2040's parts each sit at the pin they serve
(decoupling caps, crystal, flash, USB series resistors, I2C pull-ups), and so do
the USB-C connector's ESD clamp, CC resistors and fuse; these parts are
placed before the other parts, so they get the closest spots. The footprints are the official KiCad ones in
`lib/footprints/`; the pin names come from the KiCad symbols and the IS31FL3733
datasheet.

| Ref | Part | Half | Role | I2C address |
| --- | --- | --- | --- | --- |
| U1 | RP2040 (QFN-56) | Right, near the inner edge | Controller, right key matrix | — |
| U2 | MCP23017-E/SS (SSOP-28) | Left | Left key matrix | 0x20 |
| U3 | IS31FL3733-QFLS4 (QFN-48) | Left | Left LEDs | 0x50 |
| U4 | IS31FL3733-QFLS4 (QFN-48) | Right | Right LEDs | 0x51 |

RP2040 pins:

| GPIO | Net |
| --- | --- |
| GP0, GP1 | `I2C_SDA`, `I2C_SCL` (I2C0) |
| GP29, 27, 25, 23, 21, 19 | `R_ROW0`–`R_ROW5` |
| GP18, 16, 14, 12, 10, 8, 6, 4, 2 | `R_COL0`–`R_COL8` |
| GP3, 5, 7, 9, 11, 13, 15, 17, 20, 22, 24, 26, 28 | Free |

The matrix uses every other pin, so that its tracks leave the 0.4 mm-pitch chip with
room for their vias. There is no interrupt line: the firmware polls the MCP23017.

The MCP23017 reads the left columns on GPA0–GPA6 (inputs with its internal
pull-ups) and drives the left rows on GPB0–GPB5. The LED drivers run their LED
supply from +5 V and their logic from +3.3 V. The left half has its own 3.3 V
regulator, so the link cable carries only +5V, GND, `I2C_SDA` and `I2C_SCL`.

### Support parts and connectors

`gen_kicad.py` packs 66 support parts on the back, each in the nearest free spot
to its chip. It keeps every courtyard 0.25 mm clear of the key parts and inside
the board outline, and keeps through holes out from under the switches on the
front. `out/bom.csv` lists every part on the board.

The link ports (J2 right, J3 left) sit on the back edge of each half, 20 mm from the
split line, so the inner edges stay free and the link cable runs behind the
keyboard. The computer's USB-C port (J1) sits on the same edge, between F9 and F10.

### Parts list and LCSC numbers

`out/bom.csv` groups the parts by value and footprint and adds the LCSC part
number, manufacturer part number, manufacturer and a note for each line. The
supplier data lives in [`lib/lcsc.csv`](lib/lcsc.csv); edit it there and rerun
`gen_kicad.py`. The script stops if a BOM line has no entry.

Every LCSC number was checked against its lcsc.com product page (part number,
maker and package) on 2026-12-16. Things to know before you order:

- The Kailh hot-swap socket (C2803348) and the KMR221GLFS buttons (C72443) had
  no LCSC stock that day. The HanElectricity CPG151101S11-16 (C41430893) is an
  in-stock socket alternative. JLCPCB assembles the sockets only with its
  Standard PCBA service, and they are easy to solder by hand.
- The LEDs are the Lite-On LTW-C230DS (white, reverse-mount 1206): 20 mA DC,
  100 mA peak (1/10 duty), Vf 2.8–3.6 V at 20 mA. The drivers give at most 42 mA
  peak and about 3.3 mA average per LED, inside both ratings. Another colour
  needs a new line in `lib/lcsc.csv` and a footprint check against its datasheet.
- The link cable is not on the board BOM: any USB-C to USB-C cable with D+/D−
  (a USB 2.0 cable is enough), as short as your setup allows, up to about 1 m.

### JLCPCB assembly files

`gen_kicad.py` also writes the two files JLCPCB's assembly order asks for, once
per board (`<half>` is `left` or `right`):

- `out/jlc_cpl_<half>.csv`: the pick-and-place file (Designator, Mid X, Mid Y,
  Layer, Rotation), all on the bottom side: 139 parts left, 192 right.
- `out/jlc_bom_<half>.csv`: the same parts in JLCPCB's BOM format (Comment,
  Designator, Footprint, LCSC Part #), one line per LCSC number.

The two boards are separate designs: order them as two PCBA designs (or panelise
them yourself).

They follow KiCad 7's "Component Placement" CSV export: absolute board
coordinates in mm with Y pointing up, and the footprint's own rotation, also on
the back. Export the Gerbers without the drill/place file origin so the two line
up. The test pads are left out because they have no part. Each hot-swap socket
is placed at its own centre, the midpoint of its two pads, not at the centre of
its switch.

Before you pay, check every part in JLCPCB's placement preview:

- **Rotation:** JLCPCB's footprints do not always share KiCad's zero rotation,
  so some parts can show up turned by 90° or 180°. Check pin 1 of the chips, the
  diode and LED cathodes, and the connectors, and fix them in the preview.
- **Connector centres:** the USB-C positions are the KiCad footprint
  origins, which sit up to 1.5 mm off the part centre. Move them in the preview if
  they look off.
- **Sockets and buttons:** JLCPCB fits the hot-swap sockets only with Standard
  PCBA. If they or the KMR2 buttons are out of stock, remove those lines and
  solder them by hand.

| Area | Parts |
| --- | --- |
| USB | J1 USB-C (HRO TYPE-C-31-M-12) on the back edge between F9 and F10, F1 500 mA PTC fuse, U5 USBLC6-2SC6 ESD protection, 5.1 kΩ CC resistors, 27 Ω series resistors |
| Power | U6 ME6211C33M5G-N regulator (+5 V to +3.3 V) |
| RP2040 | U7 W25Q128JVS flash, Y1 12 MHz crystal with 15 pF load capacitors and 1 kΩ, decoupling, SW89 BOOTSEL and SW90 RESET buttons, SWD test pads TP1–TP3 |
| I2C | 2.2 kΩ pull-ups on the right half |
| LED drivers | 20 kΩ R_EXT, 22 µF bulk and 470 nF + 100 nF decoupling per supply pin, per driver |
| Link, right half | J2 USB-C on the back edge (20 mm from the split), F2 500 mA PTC fuse on its 5 V, U8 USBLC6-2SC6 ESD protection on SDA/SCL |
| Link, left half | J3 USB-C on the back edge (20 mm from the split), U9 USBLC6-2SC6, U10 ME6211 3.3 V regulator with 1 µF in and out |

The link ports use a USB-C receptacle only as a cheap, sturdy, reversible
connector; they do not speak USB:

| USB-C pins | Net |
| --- | --- |
| VBUS (A4, A9, B4, B9) | +5V (on the right half through F2) |
| GND (A1, A12, B1, B12), shell | GND |
| D+ (A6, B6) | `I2C_SDA` |
| D− (A7, B7) | `I2C_SCL` |
| CC1, CC2, SBU | Not connected |

Both orientations of the plug work, because D+ and D− are wired on both rows.
The CC pins are open, so a computer or charger plugged into a link port with a
USB-C to USB-C cable sees no device and gives no power. A USB-A to USB-C cable
or an old charger puts 5 V on VBUS whatever the CC pins say: on the right half
that feeds the board's +5V through F2, alongside the computer's own supply. Plug
only the link cable into the link ports. Use any USB-C to USB-C cable with the
USB 2.0 wires. I2C is not made for cables: the firmware starts the bus at 100 kHz. With
the 2.2 kΩ pull-ups 400 kHz should work up to about 1 m, and it gives faster
scans while the backlight animates: try it with your cable (`I2C1_CLOCK_SPEED`
in `config.h`) and go back to 100 kHz if left-half keys drop out.

### Key and LED matrix

Each half has its own key matrix and LED matrix, so the halves share only I2C.
The rows are the physical rows. The columns follow the number row of each half;
keys in shorter rows go to the nearest column.

Left half, 6 × 7 on the MCP23017 (13 of its 16 pins):

```
row0 Esc   F1    F2    F3    F4    F5    F6
row1 Home  `     1     2     3     4     5
row2 PgUp  Tab   Q     W     E     R     T
row3 PgDn  Caps  A     S     D     F     G
row4 End   Shift Z     X     C     V     B
row5 .     Ctrl  Fn    Alt   .     Win   Space
```

Right half, 6 × 9 on the RP2040 (15 GPIO):

```
row0 F7    F8    F9    F10   F11   F12   PrSc  ScLk  Pause
row1 6     7     8     9     0     -     =     Bksp  Del
row2 Y     U     I     O     P     [     ]     \     Ins
row3 .     H     J     K     L     ;     '     Enter .
row4 .     N     M     ,     .     /     Shift Up    .
row5 .     Space .     Menu  Alt   Ctrl  Left  Down  Right
```

The key matrix runs COL2ROW: column to switch pad 1, switch pad 2 to the diode
anode, diode cathode to the row. Each LED sits at the same row and column on its
half's IS31FL3733: anode to SW(row + 1), cathode to one of its 16 CS
outputs. The columns use mostly every other output, again for the tracks: CS14, 12,
10, 8, 6, 3, 1 on the left and CS16, 14, 13, 12, 10, 8, 6, 3, 1 on the right (`LED_CS` in
`gen_kicad.py`).

| Net | Connects |
| --- | --- |
| `L_ROW0`–`L_ROW5`, `R_ROW0`–`R_ROW5` | Diode cathodes in a row |
| `L_COL0`–`L_COL6`, `R_COL0`–`R_COL8` | Switch pad 1 in a column |
| `Net-(Dn-A)` | Switch pad 2 to the anode of its diode |
| `L_LED_SW1`–`L_LED_SW6`, `R_LED_SW1`–`R_LED_SW6` | LED anodes in a row |
| `L_LED_CSn`, `R_LED_CSn` | LED cathodes in a column; n = the driver's CS output |

`keys_kicad.csv` lists the row, column, SW and CS of every key.

### Case

![Case preview: top view and both halves at a 10° tent](out/case/case_preview.png)

`scripts/gen_case.py` builds the case from the KiCad board, so it always matches
the PCB outline and parts. Each half has its own case, palm rest and plate.

- **Case:** the PCB sits in a pocket 0.5 mm larger than its outline, on a post
  under almost every key (37 left, 47 right; the other keys have no room
  between their back-side parts). The posts carry the hot-swap sockets when you
  press switches in. The plate covers the whole case and is screwed to the wall
  tops. Plate top to PCB top is 5.0 mm, as the MX spec asks.
  The case is 14.6 mm tall at the plate top before the feet.
- **Joining:** the inner walls follow the steps between the keys. Three 6 × 2 mm disc
  magnets per half sit in pockets in these walls. Glue them in with opposite poles
  facing each other. The halves join only when both lie flat, without tent legs; put
  stick-on rubber feet under the cases.
- **Palm rests:** a tray with a 3 mm rim, for a cushion you glue in.
- **Feet:** each half stands on four M6 threaded feet at its corners and each
  palm rest adds two. Each half tents about the line through its two outer feet,
  which stay short. `out/case/feet.csv` lists how much longer every other foot
  must be for 0–15°: at 10° the inner feet are about 25–27 mm longer on the left
  half and 32–35 mm on the right. Leave at least 3 mm of the outer feet showing:
  the foot bosses reach 6.5 mm past the tent line and drop 1.7 mm at 15°. Use M6
  screws or threaded rod with lock nuts, or levelling feet. A foot needs about
  12 mm in the insert, so the screw length is 12 mm + your outer foot length +
  the `feet.csv` value (about 52 mm for the right inner back foot at 10°).
- **Tent legs:** once you know your angle, print a set of legs for it instead
  of long screws: `tent_legs_<half>_<deg>deg.stl` (6°, 8° and 10° by default,
  others with `--tent`). Each is an 18 mm-wide column under one M6 insert, with its
  bottom cut at the tent angle so it stands flat on the desk, held by an M6
  button-head screw (ISO 7380) from below in a counterbore. A nub on its top
  goes into a 3.4 mm pin hole next to the insert, so the leg cannot turn. The
  outer legs are 8 mm; at 10° the right inner legs are 40–43 mm.
  `tent_legs.csv` lists every leg's length, screw and counterbore depth. The
  dots on a leg's top face say where it goes: 1 outer back, 2 outer front,
  3 inner back, 4 inner front, 5 and 6 under the palm rest (5 nearer the outer
  edge). `feet.csv` numbers the palm rest feet the same way: palm rest 1 is
  the one nearer the outer edge.
- **Openings:** a USB-C slot for the computer cable in the back wall of the right
  case (between F9 and F10), a USB-C slot for the link cable in the back wall of each case, near the
  inner corner, and a
  3 mm hole under BOOTSEL and RESET (press them with a pin). The receptacles sit
  at the PCB edge, 6.5 mm behind the outside of the wall, so the plug's moulded
  body goes about 6 mm into the wall. The opening is 16 × 10 mm through the
  wall, which takes most cables; check yours, or change `USB_PLUG`.
- **Plate:** `plate_left.dxf` and `plate_right.dxf`, 1.5 mm, 14 × 14 mm switch
  cutouts and Cherry stabiliser cutouts (both orientations, so any Cherry-style
  stabiliser fits). Have them laser-cut in aluminium or steel, or made in FR4.

Fasteners for the whole keyboard:

| Part | Qty | Where |
| --- | --- | --- |
| M2 heat-set insert (3.2 mm hole, 4 mm long) and M2 × 5 screw | 15 | plate to wall tops (7 left, 8 right) |
| M3 heat-set insert (4.0 mm hole, up to 5.7 mm long) and M3 × 6 button-head screw | 4 | in the underside of the case front wall; the screws go up through the palm rest tongues |
| M6 heat-set insert (8.0 mm hole, 12.7 mm long) | 12 | feet: 4 per case, 2 per palm rest |
| M6 foot (screw or threaded rod with lock nut and rubber cap, or levelling foot) | 12 | see `feet.csv` for the lengths |
| or: printed tent legs and M6 button-head screws (ISO 7380, 12–45 mm) | 12 | see `tent_legs.csv` for the screw per leg |
| Disc magnet 6 × 2 mm, neodymium | 6 | inner walls, 3 per half |
| Wrist cushion, cut to about 131 × 69 and 160 × 69 mm | 2 | palm rest trays |
| USB-C to USB-C cable (USB 2.0 is enough), short | 1 | link between the halves |

Print the cases and palm rests flat side down, without supports. PETG or PLA,
0.2 mm layers, 3–4 walls, 15–20% infill. The right case is 209 × 151 mm, so it
fits a 220 × 220 mm bed. Print the tent legs as they come in the STL, standing
on their angled bottom (the face that goes on the desk), without supports; add
a thin rubber pad under each if they slide.

Assembly, per half:

1. Press in the heat-set inserts and glue in the magnets.
2. Lay the PCB in its case, with the USB-C ports in their slots.
3. Screw the plate to the wall tops, then press the switches through the plate
   into the sockets.
4. Slide the palm rest tongues under the case front and fix them from below.
5. Screw in the feet and set them from `feet.csv` for the tent you want, or
   screw on the printed tent legs, nub into its pin hole.
6. Join the halves with the link cable (J3 left to J2 right) and plug the right
   half into the computer.

## Repository layout

```
.
├── scripts/
│   ├── geom.py            # key geometry (no dependencies)
│   ├── make_mockup.py     # 1:1 paper mockup, two A4 pages
│   ├── gen_kicad.py       # KiCad board, key CSV and preview image
│   ├── gen_qmk.py         # QMK/Vial keyboard files from the key CSV
│   ├── gen_case.py        # 3D-printed case, palm rests, plates (CadQuery)
│   ├── route_board.py     # Freerouting round trip and GND pours (KiCad pcbnew)
│   ├── finish_routes.cpp  # router for the connections Freerouting leaves open
│   ├── finish_routes.py   # moves boards in and out of finish_routes (KiCad pcbnew)
│   └── kicad_mod.py       # reads KiCad footprints, mounts them on the back
├── docs/BUILD_GUIDE.md    # step-by-step build guide for beginners
├── docs/hand_routing.md   # how the boards are routed, and fixing them by hand
├── docs/images/           # layout overview, renders and concept image
├── lib/footprints/        # official KiCad footprints for chips, connectors, passives
├── lib/lcsc.csv           # LCSC and manufacturer part numbers for the BOM
├── out/
│   ├── ergo_tkl_left.kicad_pcb, .kicad_pro # left board (parts and nets) and its design rules
│   ├── ergo_tkl_right.kicad_pcb, .kicad_pro# right board
│   ├── ergo_tkl_*_routed.kicad_pcb         # boards after autorouting (route_board.py)
│   ├── ergo_tkl_*_final.kicad_pcb          # finished boards, the ones to order
│   ├── route/                              # Specctra DSN/SES files for Freerouting
│   ├── keys_kicad.csv                      # position, angle, matrix and LED cell per key
│   ├── kicad_preview.png                   # rendered preview of the board
│   ├── bom.csv                             # bill of materials with LCSC numbers
│   ├── jlc_bom_*.csv, jlc_cpl_*.csv        # JLCPCB assembly BOM and pick-and-place, per board
│   ├── case/                               # case_*.stl, palm_rest_*.stl, plate_*.dxf,
│   │                                       # assembly.step, feet.csv, case_preview.png,
│   │                                       # tent_legs_*_<deg>deg.stl, tent_legs.csv
│   └── ergo_tkl_v7_mockup_A4.pdf           # paper mockup
├── firmware/ergo_tkl/     # QMK keyboard folder (keyboards/ergo_tkl)
│   ├── keyboard.json      # data-driven keyboard definition (generated)
│   ├── ergo_tkl.c         # LED table and lock indicators (generated)
│   ├── matrix.c           # custom matrix: RP2040 pins + MCP23017
│   ├── leds.c, leds.h     # LED driver: sends one LED row per key scan
│   ├── config.h           # I2C pins, LED driver addresses, bootloader
│   ├── halconf.h, mcuconf.h, rules.mk
│   ├── keymaps/default/   # keymap.c (generated)
│   ├── keymaps/vial/      # keymap.c, vial.json, config.h, rules.mk (generated)
│   └── led_map.csv        # LED index -> driver, SW, CS (generated)
├── LICENSE                # which licence covers which part
├── LICENSES/              # full licence texts
├── requirements.txt
└── CLAUDE.md              # design decisions and working notes
```

## Installation

### Requirements

- Python 3.10 or newer
- [reportlab](https://pypi.org/project/reportlab/) for the paper mockup
- [matplotlib](https://pypi.org/project/matplotlib/) for the board and case previews
- [CadQuery](https://pypi.org/project/cadquery/) for the case
- [KiCad](https://www.kicad.org/) 8 to open the boards (the routing step uses
  the `kicad/kicad:8.0` Docker image)
- [Freerouting](https://github.com/freerouting/freerouting) 2.6 and Java 25 for
  autorouting (the `eclipse-temurin:25-jre` Docker image works)

`requirements.txt` pins the exact tested versions (reportlab 5.1.3,
matplotlib 3.11.2, cadquery 2.8.0).

### From source

```bash
git clone git@gitea:ebal/ergo_tkl.git
cd ergo_tkl
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

### Quick start with Make

A `Makefile` wraps the common generation steps:

```bash
make kicad      # regenerate KiCad boards, BOM and JLC files
make firmware   # regenerate QMK/Vial files from keys_kicad.csv
make mockup     # regenerate the 1:1 paper mockup
make case       # regenerate 3D-printed case and plates (needs CadQuery)
make test       # run the smoke test: checks key count, matrix, LEDs, BOM
make ci         # same as `make test`, intended for CI runners
make ci-case    # regenerate the case, fail if the committed files differ
                # (the weekly CI job runs this; CadQuery is too heavy for the main CI)
```

`make test` (and `make ci`) runs `scripts/smoke_test.py`, which verifies that
`keys_kicad.csv`, the two `.kicad_pcb` files, `bom.csv` and the QMK files are
internally consistent (88 keys with one switch, diode and LED each per half,
12 × 9 matrix, 88 LEDs, valid Vial layout, `keyboard.json`, `led_map.csv` and
the generated LED table all agreeing with the CSV, every LED on its driver pins, the key matrix
pins of `matrix.c` on the right nets,
no missing LCSC numbers for real parts). It also checks the finished `_final`
boards: same parts, nets and outline as the generated ones, and GND zones that
follow the outline and hold copper. Run it after any change to the geometry or generation scripts.

The CI workflow (`.gitea/workflows/ci.yml`) runs `make ci`, then fails if
any committed file changed or a new file appeared under `out/` or
`firmware/`: the generated files in the repo must match the generators.
After changing a generator, run `make test` and commit what it rewrote.
Preview PNGs are not compared, because matplotlib writes its version
into them. A second workflow (`.gitea/workflows/case.yml`) runs weekly:
it regenerates the case with `make ci-case` and fails if the committed case
files differ, since the main CI does not install CadQuery.

## Usage

### Generate the KiCad board

```bash
python3 scripts/gen_kicad.py --out out
```

Expected output:

```
U1 square at (326.52, 171.90) angle 0, moved 0.0 mm
U2 square at (198.89, 171.90) angle -90, moved 0.0 mm
U3 square at (153.18, 171.90) angle 0, moved 0.0 mm
U4 square at (412.25, 171.90) angle 0, moved 0.0 mm
board left: 40 keys, 139 parts, 72 nets
board right: 48 keys, 195 parts, 106 nets
chip nets 19
switches 88 diodes 88 leds 88 left 40 right 48
matrix L 6x7, R 6x9, nets 173
ics U1=RP2040 U2=MCP23017-E/SS U3=IS31FL3733-QFLS4 U4=IS31FL3733-QFLS4
support parts 66 nets 173
bom lines 32 parts 334
jlc left: parts 139 lines 13
jlc right: parts 192 lines 22
```

This writes one board per half, `out/ergo_tkl_left.kicad_pcb` and
`out/ergo_tkl_right.kicad_pcb`. Each is a 4-layer board: In1.Cu is a solid GND
plane (a zone over the whole outline; it is filled when you press B in KiCad or
run `route_board.py import`), F.Cu, In2.Cu and B.Cu carry signals and power.
Each board has a `.kicad_pro` holding JLCPCB design
rules (0.15 mm clearance, 0.127 mm minimum track, 0.3 mm copper to edge,
0.6/0.3 mm vias) and net
classes (Power and USB 0.25 mm, others 0.2 mm). It also writes
`out/keys_kicad.csv`, `out/bom.csv` (both halves), `out/jlc_bom_<half>.csv`,
`out/jlc_cpl_<half>.csv` and `out/kicad_preview.png`. Without `--out`, the files
go to the current directory. It takes about 15 seconds, most of it packing the
support parts.

### Check and route the boards

Run KiCad's DRC on a generated board (it reads the `.kicad_pro` next to it):

```bash
docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $PWD:/w -w /w kicad/kicad:8.0 \
  kicad-cli pcb drc -o out/drc_left.rpt out/ergo_tkl_left.kicad_pcb
```

Both unrouted boards report 0 violations; every net is still unconnected (the
GND plane is not filled yet).

Autorouting is a round trip through Freerouting. `route_board.py` exports a
Specctra DSN per half, moving the outline and the LED cutouts 0.15 mm inwards so
Freerouting keeps KiCad's 0.3 mm edge clearance. Freerouting sees In1.Cu as a GND
plane, so it connects GND pins with a via and routes on the other three layers. After Freerouting, it imports
the routes into `out/ergo_tkl_<half>_routed.kicad_pcb`, widens the tracks
Freerouting necks down into the fine-pitch chip pads (0.12 mm) to the 0.127 mm
minimum, removes zero-length stubs and track pieces that lie wholly inside a pad of
their own net, adds a GND pour on F.Cu and B.Cu and fills it. The generated boards stay
untouched. `route_board.py pour` makes the two GND pours of the `_final` boards anew
(`--suffix routed` for the others) and leaves tracks and parts alone.

```bash
K="docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $PWD:/w -w /w kicad/kicad:8.0"
$K python3 scripts/route_board.py export
for h in left right; do
  docker run --rm --network none -u $(id -u):$(id -g) -e HOME=/tmp \
    -v $PWD/freerouting-2.6.0.jar:/fr.jar:ro -v $PWD/out/route:/r -w /r eclipse-temurin:25-jre \
    java -Xmx3g -Djava.awt.headless=true -jar /fr.jar --gui.enabled=false \
    --usage_and_diagnostic_data.disable_analytics=true \
    --router.fanout.enabled=false --router.optimizer.enabled=false \
    --router.autorouter.max_passes=7 \
    --router.autorouter.priority_net_classes=Power,USB,Chip \
    -de ergo_tkl_$h.dsn -do ergo_tkl_$h.ses
done
$K python3 scripts/route_board.py import
$K kicad-cli pcb drc -o out/drc_right_routed.rpt out/ergo_tkl_right_routed.kicad_pcb
```

The USB-C receptacles (J1, J2, J3) have their data pads in the order B7 A6 A7 B6
(D−, D+, D−, D+), so the two pairs cross, and Freerouting never joined them.
`gen_kicad.py` pre-routes these joins, locked (two vias joined on In2.Cu for D−,
a B.Cu loop round one of them for D+); KiCad hands them to Freerouting as fixed
wiring, and the router works round them.

Freerouting leaves 10 to 20 connections open on each half, most of them at the
0.4 mm-pitch chips, and more passes do not help. `finish_routes.cpp` closes them. It is a
small grid router that may push its way through other tracks: what it crosses is
ripped up and routed again, and crossed places get more expensive until all nets
fit. Pads, holes, board edges and the locked USB-C joins are never crossed.

```bash
g++ -O3 -march=native -o out/route/finish scripts/finish_routes.cpp
for h in left right; do
  $K python3 scripts/finish_routes.py dump out/ergo_tkl_${h}_routed.kicad_pcb out/route/$h.txt
  out/route/finish out/route/$h.txt out/route/$h.out 3000
  $K python3 scripts/finish_routes.py load out/ergo_tkl_${h}_routed.kicad_pcb out/route/$h.out \
    out/ergo_tkl_${h}_final.kicad_pcb
  $K kicad-cli pcb drc --severity-all -o out/drc_${h}_final.rpt out/ergo_tkl_${h}_final.kicad_pcb
done
```

The right board also got five short GND tracks at the end. Both `_final` boards have 0
violations and 0 unconnected items.
[docs/hand_routing.md](docs/hand_routing.md) has the details and how to fix things by
hand. The project files offer 0.127 and 0.15 mm track widths for the chip pins.

Download the Freerouting jar from its GitHub releases page first. With
`--network none` and analytics off it sends nothing. Freerouting writes the SES
only when it stops; a half takes from minutes to hours. Check the routed boards
in KiCad, above all the USB pair, the crystal and the chip fan-outs.

### Generate the QMK/Vial firmware files

```bash
python3 scripts/gen_qmk.py
```

Expected output:

```
keys 88 matrix {'rows': 12, 'cols': 9} leds 88
```

This reads `out/keys_kicad.csv` and writes the generated files in
`firmware/ergo_tkl/`: `keyboard.json`, `ergo_tkl.c`, `keymaps/default/keymap.c`,
`keymaps/vial/`, `keymaps/test/` and `led_map.csv`. `matrix.c`, `leds.c`, `leds.h`, `config.h`,
`halconf.h`, `mcuconf.h` and `rules.mk` are written by hand. `keyboard.json` is QMK's data-driven keyboard
file (QMK used to call it `info.json`):

- One `LAYOUT` with all 88 keys at their real position, in reading
  order: row by row, left half then right half.
- A 12 × 9 matrix: rows 0–5 are the left half (columns 0–6, read through the
  MCP23017), rows 6–11 the right half (columns 0–8).
- `custom_lite` matrix pins, COL2ROW diodes, RP2040 with its built-in bootloader.
- LED matrix on the IS31FL3733 (`leds.c`, a custom QMK driver), brightness capped at 128 of 255 for the USB power
  budget. LED *i* is the key at `LAYOUT` position *i*.

`ergo_tkl.c` holds the IS31FL3733 LED table in the same order (driver 0 = left,
1 = right) and lights Caps Lock and Scroll Lock at full brightness while they
are on. `led_map.csv` lists the same table for reading.

`matrix.c` scans the right half on the RP2040 pins and the left half through the
MCP23017. When no left key is down it reads the MCP23017 once per scan. If the
left half stops answering, its keys read as released and the firmware sets the
MCP23017 up again once a second. When the left half comes back it also sets up
the left LED driver again, so you can plug the link cable in while the keyboard
runs.

`leds.c` sends the LED frames. QMK's own driver sends a whole frame at once, which
takes about 40 ms at 100 kHz with no key scan in between. `leds.c` sends one
changed LED row after each key scan instead, about 2 ms, so an animated backlight
does not hold up typing.

The keymap has two layers. Layer 0 is the printed legends. Hold Fn (left half) or
Pause (right half) for layer 1:

| Key | Action |
| --- | --- |
| Esc or F12 | Enter the bootloader (Pause + F12 works with the right half alone) |
| F5 | LEDs on/off |
| F6 / F7 | Previous / next LED effect |
| F8 / F9 | LED brightness down / up |
| F10 / F11 | Effect speed down / up |
| Left Alt | Swap the left Alt and Win keys (Windows order) |
| Win | Left Alt and Win as printed (Mac order) |

The keyboard remembers the swap. Tapping Pause still sends Pause. You can also enter the bootloader by holding
Esc while you plug the keyboard in, or by pressing RESET twice.

The USB VID/PID (`0xFEED`/`0xE7C1`) are placeholders. [pid.codes](https://pid.codes/)
hands out free VID/PIDs for open-source hardware; apply before publishing a release.

### First-hardware test keymap

`keymaps/test/` is meant for the very first power-on. It has the same legends
on layer 0, but every key press/release prints its matrix row, column and
keycode to the QMK console. Layer 1 (hold Fn or Pause) gives quick LED and bootloader
tests:

| Key | Action |
|---|---|
| Esc or F12 | Enter the bootloader |
| F5 | Toggle LED walk mode (lights one LED at a time) |
| F6 | Toggle all LEDs off |
| F7 | Toggle all LEDs on |
| F8 / F9 | LED brightness down / up |
| F10 / F11 | Effect speed down / up |

Build and watch the console:

```bash
cd ~/qmk_firmware
make ergo_tkl:test
qmk console
```

Press every key and confirm the printed `row`/`col` matches the physical
position. Then use F5 to walk the LEDs and confirm each LED lights in the right
order. The test patterns replace the running effect until you press the same
key again. In this keymap Pause only switches the layer: it does not send Pause. After that, switch to the `default` or `vial` keymap for normal use.

### Build and flash the firmware

Copy the keyboard folder into a QMK checkout and build:

```bash
cp -r firmware/ergo_tkl ~/qmk_firmware/keyboards/
cd ~/qmk_firmware
make ergo_tkl:default
```

For Vial, use a [vial-qmk](https://github.com/vial-kb/vial-qmk) checkout
instead and build `make ergo_tkl:vial`. Upstream QMK does not accept Vial
keymaps, so `qmk lint` reports `keymaps/vial` there; that is expected.

To flash, enter the bootloader. The keyboard shows up as a USB drive named
`RPI-RP2`; copy the `.uf2` file onto it.

### Generate the case

```bash
python3 scripts/gen_case.py
```

Expected output:

```
case L: posts 37, plate screws 7
case R: posts 47, plate screws 8
plate left: 271 DXF entities
plate right: 340 DXF entities
USB-C slots: left J3, right J1 J2
case_left: 176 x 151 mm
case_right: 209 x 151 mm
palm_rest_left: 137 x 81 mm
palm_rest_right: 166 x 81 mm
```

It also prints the leg lengths per tent angle (`tent legs right 10 deg: 1 8 mm,
2 8 mm, 3 43 mm, ...`); `--tent 7 9` prints legs for other angles.

This reads both board files and `out/keys_kicad.csv` and writes the files in
`out/case/`; it takes about 45 seconds. Each STL is turned to lie flat at the
origin, ready for the slicer. `assembly.step` has every part with the PCBs, the
right half moved 20 mm to the right, to check in a CAD viewer. The script stops
if a part is not a single valid solid, if a part hits the PCB or another part,
if a USB-C mouth is not at its board edge, if a part does not fit a 256 mm
bed, if the joined halves touch or leave the wrong gap, if the magnets do not face each other, or if a tent leg misses its pin hole, does not stand flat in the desk plane
of its half, or leaves the tented case less than 1 mm above the desk. Change the sizes in the parameter block at the top of the script.

### Print the paper mockup

```bash
python3 scripts/make_mockup.py out/ergo_tkl_v7_mockup_A4.pdf
```

Print both pages at 100% (no fit-to-page) and check the 100 mm scale bar. Each page
holds one half. Cut along the dashed, stepped line only. Push the cut edges together
to try the joined keyboard, or turn each sheet until its desk line is parallel to
the desk edge for the 17.1° position.

### Use the geometry in your own script

```python
import geom                      # run from scripts/, or add it to sys.path

for k in geom.K[:3]:
    print(k["l"], k["g"], round(k["gx"], 2), round(k["gy"], 2))

print(geom.case_outline("L"))    # corners of the left case, mm
```

`gx` and `gy` are key centres in mm with the y axis pointing down; the right half is
moved `HALF_GAP` (40 mm) to the right.

## Roadmap

1. Test the firmware on the first assembled board: matrix scan of both halves,
   the LED table, the bootloader keys. Get a real USB VID/PID (a free one from
   [pid.codes](https://pid.codes/) works for open-source hardware).
2. Print the paper mockup and check the layout. Then export Gerbers and drill files from the routed `_final` boards
   ([docs/hand_routing.md](docs/hand_routing.md), "Finish and check") and check
   the part rotations in JLCPCB's placement preview.
3. Print one case half, check the fit of the PCB, the plate and both USB-C
   plugs, then print the rest. Find your tent angle with adjustable feet, then
   print the tent legs for it.
4. Place one combined order for PCBs and parts from EU sources.

### Open questions

- USB 2.0 gives 500 mA, so limit the LED current in the driver and add a
  resettable fuse.
- Two 2U Space keys and a 1.75U right Shift: check the keycap set before buying.
- The 34° total splay is large. The tent angle (6–10°) still needs testing on the
  mockup.
- I2C over the link cable: 100 kHz by default; 400 kHz should work up to about
  1 m, check it with your cable before raising the clock.

## Contributing

This is a personal build, but suggestions and issues are welcome. If you change
the geometry, edit `scripts/geom.py` only, then regenerate everything (`make all test`)
and route the boards again.

## License

Copyright (c) 2026 Evaggelos Balaskas. [LICENSE](LICENSE) says which file has
which licence; the full texts are in [LICENSES/](LICENSES).

| Part | Licence |
| --- | --- |
| Hardware: boards, parts lists, case, plates (`out/`, `lib/lcsc.csv`) | [CERN-OHL-S-2.0](LICENSES/CERN-OHL-S-2.0.txt) |
| Firmware and scripts | [GPL-2.0-or-later](LICENSES/GPL-2.0-or-later.txt) |
| Guides and pictures | [CC-BY-SA-4.0](LICENSES/CC-BY-SA-4.0.txt) |
| KiCad footprints in `lib/footprints/` | CC-BY-SA-4.0 with the KiCad exception, from the KiCad project ([SOURCE.md](lib/footprints/SOURCE.md)) |

You may build, change and sell the keyboard. If you pass on a changed version,
share its sources under the same licence.
