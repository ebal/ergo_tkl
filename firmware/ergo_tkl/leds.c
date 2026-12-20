// Copyright 2026 Evaggelos Balaskas
// SPDX-License-Identifier: GPL-2.0-or-later
//
// LED matrix driver ("custom") for the two IS31FL3733.
//
// QMK's own flush sends every PWM register of both chips in one go: about 40 ms
// at 100 kHz, with no key scan in between. Here a flush only marks the frame as
// ready, and housekeeping_task_kb() sends one changed row (SW line) after each key
// scan, about 2 ms at 100 kHz. Only SW1-6 carry LEDs. Chip setup is QMK's
// is31fl3733-mono.c.

#include "quantum.h"
#include "i2c_master.h"
#include "is31fl3733-mono.h"
#include "leds.h"

#define LED_DRIVERS IS31FL3733_DRIVER_COUNT
#define LED_ROWS 6   // SW1-6
#define LED_COLS 16  // CS1-16, one PWM register each
#define ALL_ROWS ((1u << LED_ROWS) - 1)
#define LED_RETRY_MS 100 // pause after a failed write, so a missing half costs no scan time

static const uint8_t addresses[LED_DRIVERS] = {IS31FL3733_I2C_ADDRESS_1, IS31FL3733_I2C_ADDRESS_2};

static uint8_t  pwm[LED_DRIVERS][LED_ROWS][LED_COLS];
static uint8_t  changed[LED_DRIVERS]; // rows drawn since the last flush, one bit each
static uint8_t  pending[LED_DRIVERS]; // rows to send
static bool     failed[LED_DRIVERS];
static uint32_t failed_at[LED_DRIVERS];
static uint8_t  next_slot; // driver * LED_ROWS + row

static bool write_regs(uint8_t driver, uint8_t reg, const uint8_t *data, uint8_t len) {
    return i2c_write_register(addresses[driver] << 1, reg, data, len, IS31FL3733_I2C_TIMEOUT) == I2C_STATUS_SUCCESS;
}

static void send_row(uint8_t driver, uint8_t row) {
    // Select the PWM page every time: a chip that was reset is back on another page.
    const uint8_t unlock = IS31FL3733_COMMAND_WRITE_LOCK_MAGIC, page = IS31FL3733_COMMAND_PWM;
    bool ok = write_regs(driver, IS31FL3733_REG_COMMAND_WRITE_LOCK, &unlock, 1)
              && write_regs(driver, IS31FL3733_REG_COMMAND, &page, 1)
              && write_regs(driver, row * LED_COLS, pwm[driver][row], LED_COLS);
    failed[driver] = !ok;
    if (ok) {
        pending[driver] &= ~(1u << row);
    } else {
        failed_at[driver] = timer_read32();
    }
}

// Send the next waiting row, taking the rows in turn. False when there is none.
static bool send_next(void) {
    for (uint8_t i = 0; i < LED_DRIVERS * LED_ROWS; i++) {
        uint8_t driver = next_slot / LED_ROWS, row = next_slot % LED_ROWS;
        next_slot = (next_slot + 1) % (LED_DRIVERS * LED_ROWS);
        if (!(pending[driver] & (1u << row))) continue;
        if (failed[driver] && timer_elapsed32(failed_at[driver]) < LED_RETRY_MS) continue;
        send_row(driver, row);
        return true;
    }
    return false;
}

static void leds_set_value(int index, uint8_t value) {
    if (index < 0 || index >= IS31FL3733_LED_COUNT) return;
    is31fl3733_led_t led;
    memcpy_P(&led, &g_is31fl3733_leds[index], sizeof(led));
    uint8_t row = led.v / LED_COLS, *p = &pwm[led.driver][row][led.v % LED_COLS];
    if (*p == value) return;
    *p = value;
    changed[led.driver] |= 1u << row;
}

static void leds_set_value_all(uint8_t value) {
    for (int i = 0; i < IS31FL3733_LED_COUNT; i++) leds_set_value(i, value);
}

static void leds_flush(void) {
    for (uint8_t d = 0; d < LED_DRIVERS; d++) {
        pending[d] |= changed[d];
        changed[d] = 0;
    }
}

const led_matrix_driver_t led_matrix_driver = {
    .init          = is31fl3733_init_drivers,
    .flush         = leds_flush,
    .set_value     = leds_set_value,
    .set_value_all = leds_set_value_all,
};

// Writing the control registers of both chips is harmless; the rows then go out
// again from pwm[], which still holds the current frame.
void leds_reinit_left(void) {
    is31fl3733_init(0);
    for (int i = 0; i < IS31FL3733_LED_COUNT; i++) is31fl3733_set_led_control_register(i, true);
    is31fl3733_update_led_control_registers(0);
    is31fl3733_update_led_control_registers(1);
    failed[0]  = false;
    pending[0] = ALL_ROWS;
}

void housekeeping_task_kb(void) {
    send_next();
}

// The main loop stops while the computer sleeps, but this is called again and again:
// send what is left, so that the LEDs do go dark.
void suspend_power_down_kb(void) {
    while (send_next()) {
    }
    suspend_power_down_user();
}
