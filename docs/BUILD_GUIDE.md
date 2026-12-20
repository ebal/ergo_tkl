# Build your own Ergo TKL v7: the beginner's guide

This guide takes you from nothing to a working keyboard, one small step at a
time. You do not need to know electronics, programming or 3D design. If you
can follow a recipe, you can follow this.

Take your time. Read each part to the end before you start it. Tick the boxes
as you go.

---

## Before anything else: where the project stands today

Be honest with yourself about this first. The design is drawn, but nobody has
built one yet.

| Step | Ready today? |
| --- | --- |
| Key layout | Drawn. Print the paper model (Part 2) and check that it suits you. |
| Circuit boards | **Not yet.** Every connection is drawn and the computer checks pass, but no board has been made and tested. |
| Keyboard software (firmware) | Written, but not yet tried on a real keyboard |
| 3D-printed case | Designed, not yet printed and tested |

What this means for you:

- **Today** you can do Part 1 (understand the keyboard), Part 2 (print the
  paper model and try it), and start Part 3 (collect the parts that are not
  on the boards).
- **Wait** for a release marked "tested" before you order circuit boards
  (Part 5). Watch this repository for it. Ordering boards early could cost you
  money for boards that do not work.

---

## Part 1: what you are building

### What it is

A full-size keyboard without the number pad (88 keys), split into **two
halves**. Each half is turned outwards a little, like a wide letter V, so your
wrists stay straight. Each half can also be **tilted up** in the middle
("tenting"), so your hands rest more like they do when you shake hands. If you
need a normal keyboard, push the halves together: their edges fit like puzzle
pieces and magnets hold them. Every
key has its own small white light under it, so you can see the keys at night.

### The specs that matter

| | |
| --- | --- |
| Keys | 88, normal QWERTY layout, no number pad, two Space keys, one Fn key |
| Halves | 2, joined by one short USB-C cable; magnets hold them together when you want one piece |
| Angle | 17° per half, 34° in total, in the standard position |
| Tilt (tenting) | Your choice, about 6° to 10°, with printed legs |
| Switches | Cherry MX RGB Brown (quiet, with a small bump you can feel) |
| Swapping switches | Yes, no soldering: switches just pull out and push in |
| Light | One white light per key, brightness adjustable |
| Connection to computer | USB-C cable, on the right half |
| Software | QMK / Vial: you can change what every key does, without programming |
| Case | 3D printed, one per half, with cushioned palm rests |
| Size | Left case 176 × 151 mm, right case 209 × 151 mm |

### Words you will see

| Word | Meaning |
| --- | --- |
| PCB | The green circuit board. The switches plug into it. |
| Switch | The part under each key that clicks when you press. |
| Hot-swap socket | A small metal socket on the board. The switch pushes into it, so no soldering is needed for switches. |
| Keycap | The plastic cap with the letter on it. |
| Stabiliser | A small wire bar under long keys (Space, Shift, Enter, Backspace) so they do not wobble. |
| Plate | A thin flat sheet with square holes. It holds the switches straight. |
| Firmware | The small program that lives inside the keyboard. |
| Heat-set insert | A small brass nut you melt into plastic with a soldering iron, so screws hold well. |
| STL | A 3D file you send to a 3D printer. |
| DXF | A flat drawing you send to a laser-cutting shop. |
| Gerber | The files a factory needs to make a circuit board. |

---

## Part 2: try it on paper first (free, 30 minutes)

Before you spend any money, check that the shape suits your hands.

You need: a printer, two A4 sheets, scissors.

1. [ ] Open the file `out/ergo_tkl_v7_mockup_A4.pdf` from this
   repository. (On the website, click the file, then "Download".)
2. [ ] Print it at **100 % size**. In the print window, turn off "Fit to page"
   or "Scale to fit". This is the most common mistake.
3. [ ] Measure the scale bar on the page with a ruler. It must be exactly
   100 mm. If it is not, print again with the size fixed.
4. [ ] Each page is one half. Cut only along the dashed line, steps included.
5. [ ] Lay both pages on your desk. First push the two cut edges together: this
   is the keyboard in one piece. Then move them apart and turn each page until
   its "desk line" is parallel to the edge of your desk. Put your fingers on
   the keys as if you were typing. Your wrists should be straight, not bent outwards.
6. [ ] To try tenting, put a book under the inner edge of each half.

If it feels wrong, stop here and open an issue on the repository: it is much
cheaper to change the design now.

---

## Part 3: what to buy

### A. Things that go on the circuit boards

The factory puts almost all the small parts on the boards for you (Part 5).
You do not buy those separately. The full list is in `out/bom.csv` if you are
curious.

### B. Things you buy yourself

| # | What | How many | Notes |
| --- | --- | --- | --- |
| 1 | Cherry MX RGB Brown switches | 88 (buy 90, spares) | "RGB" means the clear housing that lets the light through. Other MX-style switches with a clear top also work. |
| 2 | Keycaps, Cherry or OEM profile | 1 set of 88 | See "Keycap sizes" below. **Check the set has two 2U Space keys and a 1.75U right Shift.** A "split" or "ergo" keycap kit helps. Shine-through keycaps let the light show through the letters. |
| 3 | **Plate-mount** stabilisers, Cherry style, 2U | 5 | For Backspace, Enter, left Shift and both Space keys. Not the screw-in (PCB-mount) kind: one of its holes is missing on the right board. |
| 4 | Plates, 1.5 mm thick | 2 (left and right) | Laser-cut from the files `out/case/plate_left.dxf` and `plate_right.dxf`. Aluminium or steel from any laser-cutting service. |
| 5 | M2 heat-set inserts (4 mm long) + M2 × 5 mm screws | 15 of each | Hold the plates. |
| 6 | M3 heat-set inserts + M3 × 6 mm button-head screws | 4 of each | Hold the palm rests. |
| 7 | M6 heat-set inserts (8 mm wide, 12.7 mm long) | 12 | For the feet. |
| 8 | M6 button-head screws (ISO 7380), 12 to 45 mm | 12 | Hold the tilt legs. **Choose your tilt first** (Part 4): the lengths depend on it, see the table below. |
| 9 | Short USB-C to USB-C cable | 1 | Joins the two halves. A cheap USB 2.0 cable is fine. Shorter is better; 1 m at most. |
| 10 | USB-C cable to your computer | 1 | Whatever fits your computer. |
| 11 | Small stick-on rubber feet | 20 | 8 under the cases for flat use, 12 under the legs if they slide. |
| 12 | Round magnets, 6 mm wide, 2 mm thick (neodymium) | 6 | Hold the halves together. |
| 13 | Gel or foam wrist cushion, about 6 to 10 mm thick, that you can cut | 2 pieces: 131 × 69 mm and 160 × 69 mm | Glued into the palm rests. Optional. |
| 14 | Super glue | 1 | For the magnets. |

M6 screws for the whole keyboard, by tilt angle:

| Screw | 6° | 8° | 10° |
| --- | --- | --- | --- |
| M6 × 12 mm | 4 | 4 | 4 |
| M6 × 16 mm | 2 | 2 | 2 |
| M6 × 25 mm | 3 | – | – |
| M6 × 30 mm | 3 | 2 | – |
| M6 × 35 mm | – | 3 | 2 |
| M6 × 40 mm | – | 1 | 2 |
| M6 × 45 mm | – | – | 2 |

`out/case/tent_legs.csv` says which screw goes in which leg.

### Keycap sizes

Most keys are 1U (one normal key wide). These are the wider ones:

| Size | Keys |
| --- | --- |
| 1.25U | left Ctrl, left Alt, Win, right Alt, right Ctrl |
| 1.5U | Tab, Backslash |
| 1.75U | Caps Lock, right Shift |
| 2U | Backspace, Space (two of them) |
| 2.25U | Enter, left Shift |

Fn and Menu are 1U. There is no long space bar.

### C. Tools

| Tool | Why |
| --- | --- |
| Soldering iron with a cone tip | To press in the heat-set inserts (no soldering of electronics needed if the factory assembles everything) |
| 3D printer with a bed of at least 220 × 220 mm, or a print service | For the cases, palm rests and legs |
| Small screwdrivers (hex keys for M2, M3, M6) | Screws |
| Switch puller and keycap puller | Usually come with the switches and keycaps |
| Tweezers, a pin or paper clip | To press the tiny reset button through its hole |
| A computer with internet | To put the software on the keyboard |

Tip: buy from shops in your own region (inside the EU if you live there) to
avoid customs fees. Put everything in as few orders as you can.

---

## Part 4: print the case

You can do this today, but the case has not been test-printed yet. Print
**one half first** and check it (step 5) before printing the rest.

1. [ ] Download the files from `out/case/`:
   - `case_left.stl`, `case_right.stl`
   - `palm_rest_left.stl`, `palm_rest_right.stl`
2. [ ] Open each file in your printer's slicer program (for example Cura,
   PrusaSlicer or OrcaSlicer). The files already lie flat. Do not turn them.
3. [ ] Settings:
   - Material: PETG or PLA
   - Layer height: 0.2 mm
   - Walls: 3 to 4
   - Infill: 15 to 20 %
   - Supports: **off**
4. [ ] Print the left case first (it is the smaller one).
5. [ ] When the board arrives (Part 5), check: does the board drop in easily?
   Do the USB-C holes line up with the plugs? If not, report it in an issue
   before printing more.
6. [ ] Print the right case and both palm rests.

### Choosing your tilt

1. [ ] Try a few angles with books or wedges under the inner edges. Most
   people like between 6° and 10°.
2. [ ] Print the tilt legs for that angle, for example
   `tent_legs_left_8deg.stl` and `tent_legs_right_8deg.stl`. They come for 6°,
   8° and 10°. Print them standing on their slanted bottom, no supports.
3. [ ] Each leg has small dots on top: 1 dot = outer back, 2 = outer front,
   3 = inner back, 4 = inner front, 5 and 6 = under the palm rest. Keep them
   in labelled bags.

---

## Part 5: order the circuit boards (only when the release says "tested")

This is the most expensive step. Do it slowly. The boards are made and
assembled by a factory (JLCPCB). You send them files, they send back boards
with the parts already on.

### Make the factory files

You need the free program **KiCad**, version 8 or newer (kicad.org).

1. [ ] Open `out/ergo_tkl_left_final.kicad_pcb` in KiCad's PCB Editor.
2. [ ] Click **Inspect → Design Rules Checker → Run DRC**. It must say
   **0 errors** and **0 unconnected items**. If not, stop: the design is not
   finished. Do not order.
3. [ ] Click **File → Fabrication Outputs → Gerbers**. Tick these layers:
   F.Cu, In1.Cu, In2.Cu, B.Cu, F.Silkscreen, B.Silkscreen, F.Mask, B.Mask,
   F.Paste, B.Paste, Edge.Cuts. **Untick "Use drill/place file origin".** Choose
   an empty folder. Click **Plot**.
4. [ ] In the same window click **Generate Drill Files**. Keep the same
   folder. Choose: format **Excellon**, oval holes **Use alternate drill
   mode**, drill origin **Absolute**, units **Millimeters**. Click
   **Generate**.
5. [ ] Zip the folder. Name it `left_gerbers.zip`.
6. [ ] Do the same for `out/ergo_tkl_right_final.kicad_pcb`
   (`right_gerbers.zip`).

### Order

The left and right boards are **two separate orders** (two designs).

1. [ ] Go to jlcpcb.com and make an account.
2. [ ] Click "Order now" and upload `left_gerbers.zip`.
3. [ ] Settings:
   - Layers: **4**
   - Thickness: 1.6 mm
   - Everything else: leave as it is
4. [ ] Turn on **PCB Assembly**:
   - Side: **Bottom** (all parts are on the back)
   - Type: **Standard** (needed for the switch sockets)
5. [ ] When asked, upload `out/jlc_bom_left.csv` (BOM) and
   `out/jlc_cpl_left.csv` (CPL, the placement file).
6. [ ] If a part shows "out of stock", see "When a part is missing" below.
7. [ ] **Check the preview carefully.** This is important. The website shows
   a picture of your board with every part on it. Zoom in on:
   - The chips (the black squares): the small dot or mark on each chip must
     sit on the same corner as the dot printed on the board.
   - The USB-C connectors: they must sit at the board edge, opening outwards.
   - A few lights and diodes: the line or mark must match the board marking.
   If something is turned the wrong way, rotate it in the preview (the website
   lets you). If you are unsure, ask in an issue and include a screenshot.
   Do not pay until you are sure.
8. [ ] Pay. Repeat for the right board with the `right` files.

### When a part is missing

- **Switch sockets** out of stock: choose part **C41430893** instead (the same
  socket from HanElectricity). If that is gone too, remove the sockets from
  the order. They are easy to solder by hand later (2 big pads each), or ask a
  friend who solders.
- **Small buttons** (BOOTSEL, RESET) out of stock: remove them. Only the
  right half has them. You can solder them by hand, or reset the keyboard
  another way (Part 7).
- **Anything else** out of stock: do not order. Ask in an issue.

---

## Part 6: put it together

Do one half fully, then the other. Work on a clean, well-lit table.

Safety: the soldering iron is hot enough to burn you badly. Use a stand,
open a window, and keep it away from cables and children.

### 6.1 Heat-set inserts (in the printed case)

1. [ ] Heat the soldering iron to about 220 °C (PLA) or 240 °C (PETG).
2. [ ] Put an insert on its hole, narrow end down.
3. [ ] Press it in slowly and straight with the iron tip. Let the iron do the
   work. Stop when the top is level with the plastic.
4. [ ] Count: M2 on the top of the walls (7 left, 8 right), M3 in the two holes under the
   front wall of each case (not in the palm rest: its tongues only have holes
   for the screws), M6 at the four corners of each case and two on each palm
   rest.
5. [ ] Let it cool for 5 minutes before touching.

### 6.2 Magnets

Each case has three round pockets in its stepped inner wall. The magnets must
pull the halves together, not push them apart, so work slowly here.

Safety: these magnets are small and strong. Keep them away from children and
pets: swallowed magnets are an emergency.

1. [ ] Stack all 6 magnets into one little tower. Mark the top of the top
   magnet with a pen. Slide it off, mark the next one the same way, and so on.
   Now every magnet has its mark on the same side.
2. [ ] **Left case:** glue the 3 magnets in with the mark facing **out** (you can
   see it).
3. [ ] **Right case:** glue the 3 magnets in with the mark facing **in** (hidden).
4. [ ] Use one small drop of super glue each. A magnet must not stick out of
   the wall.
5. [ ] Let the glue dry for a few hours, then hold the two cases next to each
   other. They must pull together.

### 6.3 Board into the case

1. [ ] Hold the board with the keys side up (the side with the many round
   holes and no parts).
2. [ ] Lower it into its case. The USB-C sockets slide into their slots in the
   case wall. Do not force it.

### 6.4 Stabilisers and plate

1. [ ] Clip the stabilisers into the long-key holes of the plate (both Space
   keys, left Shift, Enter, Backspace). The plate takes them either way round; put all
   the wires on the same side (most people put them towards the bottom).
2. [ ] Lay the plate on top of the case.
3. [ ] Screw it down with the M2 screws. Snug, not tight.

### 6.5 Switches

1. [ ] Look at a switch: two small metal legs at the bottom. Make sure they
   are straight. Bent legs are the number one problem.
2. [ ] Line it up with the hole: the clear window of the switch faces the
   **bottom** of the keyboard (towards you), the legs face the top.
3. [ ] Push it straight down through the plate until it clicks. Rest the
   case on a flat table while you do it: the posts inside the case hold the
   board up from below.
4. [ ] Repeat for all keys. Do not put keycaps on yet.

### 6.6 Palm rest and legs

1. [ ] Slide the palm rest tongues under the front of the case. Screw from
   below with the M3 screws.
2. [ ] Put each tilt leg on its spot (check the dots), with its small nub in
   the small hole. Screw it from below with the M6 screw.
3. [ ] Cut the cushion so it fits inside the raised edge of the palm rest. Glue
   it in with double-sided tape or the glue its maker suggests.

### 6.7 Using it in one piece

The halves only fit together when both lie flat.

1. [ ] Take off all the tilt legs.
2. [ ] Stick a small rubber foot near each corner, under each case (4 per case).
3. [ ] Push the two stepped edges together until the magnets grab. The short
   cable stays plugged in and makes a small loop behind the keyboard.

---

## Part 7: give the keyboard its software

You only do this once. After that, you change keys with a normal program.

### Get the firmware file

1. [ ] If the repository has a "Releases" page with a file ending in `.uf2`,
   download `ergo_tkl_vial.uf2`. Skip to "Put it on the keyboard".
2. [ ] If there is no ready file, someone has to build it. Follow the QMK
   guide at docs.qmk.fm ("Setting up your environment"), copy the folder
   `firmware/ergo_tkl` into `qmk_firmware/keyboards/`, and run
   `qmk compile -kb ergo_tkl -km default`. For Vial, use the vial-qmk version
   of QMK and `-km vial`. This guide uses the Vial version: the Vial program
   cannot see a keyboard with the `default` one. If this sounds hard, ask in an issue: someone can
   build the file for you.

### Put it on the keyboard

All the USB-C ports are on the back edge. Check which is which first:

| Port | Where | For |
| --- | --- | --- |
| Left half, the only port | near the middle of the keyboard | short cable between the halves |
| Right half, **inner** port | near the middle of the keyboard, behind F7 | short cable between the halves |
| Right half, **outer** port | behind F9 and F10 | computer |

**Never plug the computer or a charger into the two ports near the middle.**

1. [ ] Join the two halves with the short USB-C cable, using the two ports near
   the middle.
2. [ ] Plug the computer into the **outer** port of the right half.
3. [ ] A new drive called **RPI-RP2** appears on your computer, like a USB
   stick. A new board has no software yet, so this should happen by itself.
   If it does not, put the keyboard into "update mode":
   - **New board:** under the right half are two small holes, 28 mm apart,
     with a button behind each. The one nearer the **back edge** (where the
     cables plug in) is **BOOTSEL**. The one nearer the **palm rest** is
     **RESET**. Hold BOOTSEL down with a pin, press and release RESET with a
     second pin, then let go of BOOTSEL.
   - **Keyboard that already has its software:** the same, or hold **Esc**
     while you plug it in, or press **RESET** twice quickly, or hold **Fn**
     and press **Esc** or **F12**. If only the right half is connected, hold
     **Pause** and press **F12**.
4. [ ] Drag the `.uf2` file onto it. The drive disappears by itself. That is
   normal: the keyboard has restarted with its new software.

### Test every key

These steps need the **Vial** firmware (`ergo_tkl_vial.uf2`). With the `default`
firmware, open a text editor and press every key instead.

1. [ ] Install **Vial** from get.vial.today (or use the web version in
   Chrome).
2. [ ] Open it. It finds the keyboard by itself.
3. [ ] Unlock it when asked: hold **Esc** and **Enter** together.
4. [ ] Open the **Matrix tester** tab. Press every key once. Each one lights
   up on the screen.
5. [ ] If a key does not light up: pull its switch out (switch puller), check
   the legs, straighten them, push it back. Try again.
6. [ ] If a whole group of left-side keys does nothing, check the short cable
   between the halves. Try another cable.

### Lights

Hold **Fn** (or **Pause**) and press:

| Key | Does |
| --- | --- |
| F5 | Lights on / off |
| F6, F7 | Change the light effect |
| F8, F9 | Darker, brighter |
| F10, F11 | Slower, faster effect |

### Windows or Mac

The left Alt and Win keys sit in Mac order: Alt first, then Win (the Mac calls it
Command), next to Space. To get the Windows order, hold **Fn** and press **Alt**: the
two keys swap. To put them back, hold **Fn** and press **Win**. The keyboard
remembers your choice.

---

## Part 8: finishing

1. [ ] Put the keycaps on. Press them straight down. Long keys: put the cap
   on the stabiliser first, then the middle.
2. [ ] Stick rubber pads under the legs if it slides.
3. [ ] Use Vial to change any key you like. The changes are saved in the
   keyboard, so they work on any computer.

You are done. Enjoy your keyboard.

---

## When something goes wrong

| Problem | Try this |
| --- | --- |
| The computer does not see the keyboard | Use another USB-C cable (some only charge). Plug it into the **outer** port of the right half (behind F9 and F10), not the one near the middle. |
| No **RPI-RP2** drive appears | Hold BOOTSEL, press RESET, let go of BOOTSEL (Part 7). Esc, RESET twice, Fn + F12 and Pause + F12 only work once the keyboard has its software. Try another USB port. |
| One key does not work | Bent switch leg. Pull the switch, straighten, push back. |
| All left-half keys fail | The short cable between the halves. Push it in fully, or try another one. Unplug and replug the keyboard. |
| One light does not work, the key does | Note which one and report it in an issue. |
| Lights are too bright or too dim | Hold Fn and press F8 or F9. |
| The halves push each other away | The magnets of one half are the wrong way round. Take that half's 3 magnets out and turn them over. |
| Alt and Win do each other's job | Hold Fn and press Win (see "Windows or Mac"). |
| A long key wobbles or sticks | Check its stabiliser is clipped in fully and the wire is in both sides. |
| The case does not fit the board | Do not file or cut the board. Report it in an issue with a photo. |

## Getting help

Open an issue on this repository. Say which Part and step you are on, what
you expected, and what happened. Add a photo if you can. There are no silly
questions.

## For the curious

Everything technical (how the boards are made from the scripts, the circuit,
the routing) is in the main [README](../README.md). You do not need any of it
to build the keyboard.

You may build this keyboard for yourself or for others, change it, and sell it.
If you pass on a changed version, share its design files under the same licence.
[LICENSE](../LICENSE) has the details.
