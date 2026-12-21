# Ideas for later

Notes on things considered but **not decided**. Nothing here is part of the
current design; CLAUDE.md is the single source of truth for v7. An idea becomes
real only when it gets its own decision, with the date, like the fixed
decisions in CLAUDE.md.

## Wireless with nice!nano (investigated 2026-12-21, deferred)

**Idea:** drop the RP2040 + QMK/Vial and go truly wireless with two
[nice!nano](https://nicekeyboards.com/nice-nano) controllers (nRF52840, BLE),
one per half, each on its own LiPo.

**Sources checked 2026-12-21:** nicekeyboards.com product page, its
docs (pinout/schematic, FAQ), and a shallow clone of zmkfirmware/zmk.

### What the nice!nano is

- nRF52840, **21 GPIOs** broken out, 3.3 V, ~20 uA quiescent, UF2
  drag-and-drop flashing, mid-mount USB-C, 3.2 mm thick, Pro-Micro-style
  outline. Current product is **v2** (ZMK board `nice_nano`, revisions
  1.0.0/2.0.0, default 2.0.0).
- Built-in LiPo charger, 100/500 mA (a BOOST jumper raises the rate; only for
  cells > 500 mAh).
- Two nice!nano-only pins worth knowing: P0.04 reads the battery voltage (ADC,
  not usable as GPIO), and one pin cuts power to the 3.3 V VCC pin, meant for
  cutting power to peripherals that draw current while idle (LEDs). That cutoff
  pin is exactly what a battery-powered backlight would need.
- Sold in the EU (nicekeyboards.com lists 42. Keebs, splitkb.com, Mechboards,
  kriscables), so sourcing is fine.

### The firmware wall (the real blocker)

- The nice!nano FAQ is explicit: **QMK is not possible** on Nordic's nRF52 line
  (SDK licensing, cannot be upstreamed); nice!nano runs **ZMK or BlueMicro**.
  Upstream QMK has no nRF52840 platform at all (its `platforms/` directory is
  avr/chibios/test only).
- So this is not a controller swap, it is a firmware-ecosystem swap:
  - **Vial is gone** (Vial is QMK-only). ZMK keymaps are YAML files rebuilt
    with `west`/Zephyr instead of the `qmk` CLI; no live GUI remapping.
  - The build chain changes (west/Zephyr SDK instead of the qmk CLI in
    `~/qmk_build`), CI changes with it.
  - ZMK does have an optional wired mode (`CONFIG_ZMK_USB`, "enable ZMK as a
    USB keyboard", and `nice_nano.zmk.yml` declares `usb` + `ble` outputs), so
    a wired fallback may survive, but it is not the default path and Vial is
    still lost.

### Where the current design collides

| Current v7 design | nice!nano / ZMK reality |
| --- | --- |
| Left half has no MCU; matrix read through an **MCP23017** over I2C | ZMK's kscan bindings are GPIO-only (`zmk,kscan-gpio-matrix/direct/demux/charlieplex`); no I2C expander. The left half would need its own controller with a direct 6x7 matrix: PCB redesign. |
| **IS31FL3733** x2 per-key backlight | **Zero IS31FL3733 references in the ZMK tree.** ZMK lighting = WS2812-style strips (underglow) and `gpio-leds`/`pwm-leds` indicators. Per-key backlight would mean: drop it, switch to per-key WS2812 (BOM + power change), or write a custom Zephyr driver (real work, and it fights ZMK power management). |
| One MCU, I2C **link cable** between the halves (5 V + GND + SDA + SCL) | BLE split: each half is its own controller with **its own battery**. The link ports J2/J3, the link I2C scheme and 5 V-over-link all disappear; the case gains battery compartments; the nice!nano's USB-C (charge/flash) lands somewhere else than `geom.USB_X` between F9 and F10. |
| RP2040 GPIO budget | The one good news: **pins fit.** Right half 6 rows + 9 cols + 2 I2C = 17 of 21; left half 6 + 7 + 2 = 15 of 21. |

### The power math

- Backlight is ~3.3 mA average per key (see bom.csv notes): 88 keys is about
  290 mA, so a ~300 mAh cell gives **about an hour with the backlight on**.
- nRF52840 sleep is tens of uA: **weeks to months** with the backlight off.
- Backlight and "wireless for weeks" are mutually exclusive **while the
  backlight is always on**. The fix is an idle timeout: off a few minutes
  after the last key, on again at the first key. That turns the math around:
  with a 60 s timeout and ~2 h of typing a day the backlight duty is ~9%,
  about 26 mA average, so a ~300 mAh cell gives **days per charge** instead of
  an hour. The wake-on-keypress is imperceptible: a changed LED frame costs
  ~2.2 ms at 100 kHz (leds.c). The nice!nano VCC-cutoff pin is the hardware
  version of the same idea (cut LED power completely in sleep), if there were
  ever a driver for the IS31FL3733.
- Firmwares checked for the timeout hook (2026-12-21): QMK has no built-in
  backlight idle timeout, but the custom leds.c frame model makes it ~20
  lines (stamp timer_read32() in matrix_scan_custom() on matrix change, blank
  in housekeeping_task_kb() after N ms idle, restore on the next key). ZMK's
  backlight behavior is manual (BL_ON/BL_OFF/BL_TOG, no auto-off), but ZMK
  tracks ACTIVE/IDLE activity events (app/src/activity.c, used by pm.c), so
  the same timeout hangs off those. Worth adding to the current wired
  firmware as well: less heat, longer LEDs, and the test-keymap patterns stay
  a manual toggle (F5).

### What it would touch in the repo

`gen_kicad.py` (second controller on the left half, USB/link sections gone),
`gen_qmk.py` becomes a ZMK shield + keymap instead of QMK/Vial, `gen_case.py`
(battery bays, new port positions), `smoke_test.py`, CI (west instead of the
qmk CLI), and a **full re-route** of both boards (the RP2040 fan-out, crystal,
flash and QSPI parts all change).

### Verdict

Deferred. The first wired board has not been built yet (Next steps 1 in
CLAUDE.md); committing to this now would invalidate the routing, BOM and case
that are about to be ordered. With the idle-timeout backlight above, wireless
becomes practical (days per charge) rather than a novelty, so this stays the
clean path if wireless becomes a priority after the first build: two
nice!nanos + ZMK, accepting no Vial and a decision on the backlight (idle
timeout on the IS31FL3733 needs a custom Zephyr driver; drop it or go WS2812
otherwise).

### Alternatives considered

- **BLE bridge dongle:** keep the RP2040 keyboard exactly as is and add a
  separate USB-HID-to-BLE relay dongle (nRF52840/ESP32, own battery). Keeps
  QMK/Vial and needs no keyboard redesign, but adds pairing/suspend quirks,
  latency and a dongle to charge. Hacky, but the cheapest experiment.
- **Bare nRF52840 on our own PCB** ("build your own nice!nano"): the same ZMK
  constraints as the module, more work, but keeps one JLC source and our own
  form factor. Only worth it if the nice!nano outline really fights the case.

## Ortholinear layout (idea, not evaluated)

**Idea:** drop the QWERTY row stagger and put every row on one column grid
(ortholinear), keeping the split, the tenting, the splay and the 88 keys.
The F-row would become a normal row; the Fn layer already exists for the
function keys and the other layer tricks.

**Where it lives:** the row table in `scripts/geom.py::_keys()` (the x offset
of each row against the column grid). Geometry is the single source of truth,
so the whole pipeline regenerates from that one change: keys_kicad.csv, the
matrix (fit_columns stops having to fold shorter rows into the number row's
grid; column counts end up roughly the same, the matrix just gets cleaner),
both boards, the LED/keymap order, case, plate, wedges and the 1:1 paper
mockup.

**What is not a data change:** the ICs currently live in the free strip
between the F-row and the number row (layout y = 1.25 U, ~12 mm high), which
exists because the staggered rows are 1.5 U apart there. Ortho rows are 1 U
apart: only ~5 mm between switch bodies, too little for the ICs. They would
need a new home (a dedicated gap row, or a band beside the keys), which moves
U1-U4 and their decoupling - a real board redesign, not a re-stagger.

**Also re-generated:** both boards need a full re-route (every switch, diode
and LED moves), the case/plate/wedge STLs and the mockup change shape, and the
smoke_test/CI diffs move with them. Same scale as the v7 rebuild, not a tweak.

**Pros:** aligned columns, a cleaner matrix, no per-row offsets to tune;
some typists strongly prefer ortho; the case outline may get narrower.

**Cons and risks:** comfort is personal and untested for these hands - the
splay (34 deg rejected, 22 deg chosen) and the tent angle were tuned *with*
the stagger; ortho removes the row stagger that lets fingers fall into the
types, so the wrist question comes back. Learning curve on top of that.

**Cheap test path, before committing:** edit the `_keys()` table to ortho,
run `scripts/make_mockup.py`, print the 1:1 pages, and type on the paper
mockup for a week. Only if it feels right, do the board redesign above.

**Status:** not evaluated; no decision.