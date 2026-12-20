// Copyright 2026 Evaggelos Balaskas
// SPDX-License-Identifier: GPL-2.0-or-later

#pragma once

// I2C0 on GP0 (SDA) / GP1 (SCL): MCP23017 and both IS31FL3733, 2.2k pull-ups
// on the right half. QMK names the pins I2C1_* whatever the peripheral. The left
// half hangs on the link cable (USB-C cable, D+ = SDA, D- = SCL). Start at 100 kHz
// for robustness over a USB-C cable; raise to 400 kHz only after you verify it
// works reliably with your cable length.
#define I2C1_CLOCK_SPEED 100000
#define I2C_DRIVER I2CD0
#define I2C1_SDA_PIN GP0
#define I2C1_SCL_PIN GP1

// LED drivers: U3 left half (ADDR2 GND, ADDR1 GND), U4 right half (ADDR2 GND,
// ADDR1 SCL). Driver 0 / 1 in g_is31fl3733_leds (ergo_tkl.c).
#define IS31FL3733_I2C_ADDRESS_1 IS31FL3733_I2C_ADDRESS_GND_GND // 0x50
#define IS31FL3733_I2C_ADDRESS_2 IS31FL3733_I2C_ADDRESS_GND_SCL // 0x51

// leds.c is a "custom" LED matrix driver, so QMK does not set this itself.
#define IS31FL3733_LED_COUNT LED_MATRIX_LED_COUNT

// The driver waits this long (ms) on an I2C write that times out (default 100).
// A badly seated link cable could otherwise stall every LED frame for about a
// second; 5 ms is plenty for a 16-byte write at 100-400 kHz.
#define IS31FL3733_I2C_TIMEOUT 5

// R_EXT 20k: 42 mA peak per LED at full global current, 1/12.75 duty. With
// max_brightness 128 (keyboard.json) all 88 LEDs on draw about 147 mA from 5 V,
// inside the 500 mA USB budget. Lower this to dim everything in hardware.
#define IS31FL3733_GLOBAL_CURRENT 0xFF

// The BOOTSEL and RESET buttons sit on the back of the board: tapping RESET
// twice also enters the bootloader, as does holding Esc while plugging in.
#define RP2040_BOOTLOADER_DOUBLE_TAP_RESET
#define RP2040_BOOTLOADER_DOUBLE_TAP_RESET_TIMEOUT 500U

// W25Q128JV flash: the default W25Q080 second-stage bootloader works with it.
