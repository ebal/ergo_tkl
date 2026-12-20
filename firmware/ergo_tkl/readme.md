# Ergo TKL

A split, Natural-style 88-key keyboard: two halves joined by a short cable, which
stand apart in a V (about 17° each) or snap together with magnets, per-key single-colour LEDs, hot-swap sockets.

* Keyboard Maintainer: ebal
* Hardware Supported: Ergo TKL PCB (RP2040, MCP23017 on the left half, two IS31FL3733)
* Hardware Availability: design files in the ergo_tkl repository (not sold)

Make example for this keyboard (after setting up your build environment):

    make ergo_tkl:default

Flashing example for this keyboard:

    make ergo_tkl:default:flash

See the [build environment setup](https://docs.qmk.fm/#/getting_started_build_tools) and the [make instructions](https://docs.qmk.fm/#/getting_started_make_guide) for more information. Brand new to QMK? Start with our [Complete Newbs Guide](https://docs.qmk.fm/#/newbs).

## Bootloader

Enter the bootloader in 4 ways:

* **Bootmagic reset**: hold Esc and plug in the keyboard
* **Keycode in layout**: hold Fn (or Pause) and press Esc or F12 (`QK_BOOT` on layer 1; Pause and F12 are both on the right half)
* **Physical reset button**: hold BOOTSEL (SW89) and press RESET (SW90) on the back of the PCB
* **Double-tap reset**: press RESET (SW90) twice quickly

## Layer 1 (hold Fn or Pause)

| Key | Action |
| --- | --- |
| Esc or F12 | Bootloader |
| F5 | LEDs on/off |
| F6 / F7 | Previous / next LED effect |
| F8 / F9 | LED brightness down / up |
| F10 / F11 | Effect speed down / up |
| Left Alt | Swap the left Alt and Win keys (Windows order: Win, Alt, Space) |
| Win | Alt and Win as printed (Mac order: Alt, Win/Cmd, Space) |

Tapping Pause still sends Pause.
