// Copyright 2026 Evaggelos Balaskas
// SPDX-License-Identifier: GPL-2.0-or-later
//
// Custom matrix ("custom_lite") for the Ergo TKL.
//
// Rows 0-5:  left half, read through the MCP23017 over I2C (the link cable
//            between the halves: 5 V, GND, SDA, SCL).
//            GPB0-5 drive the rows L_ROW0-5, GPA0-6 read the columns L_COL0-6.
// Rows 6-11: right half, straight on the RP2040.
//            odd GPIOs 29-19 drive R_ROW0-5, even GPIOs 18-2 read R_COL0-8
//            (every other pin, for the routing: ROW_GPIO and COL_GPIO in gen_kicad.py).
//
// Diodes are COL2ROW (cathode on the row): a row is driven low and a pressed
// key pulls its column low. Columns use pull-ups.
//
// If the left half does not answer (cable out, chip not ready), its rows read
// as released and the MCP23017 is set up again once a second, so the left half
// can be plugged in while the keyboard runs. Its LED driver (U3, driver 0) lost
// its settings with the power, so it is set up again too.

#include <stdbool.h>
#include <stdint.h>
#include "matrix.h"
#include "gpio.h"
#include "i2c_master.h"
#include "timer.h"
#include "wait.h"
#ifdef LED_MATRIX_ENABLE
#    include "leds.h"
#endif

#define LEFT_ROWS 6
#define RIGHT_ROWS 6
#define RIGHT_COLS 9
#define LEFT_COL_MASK 0x7F // GPA0-6

// MCP23017, A2-A0 to GND: 0x20 (QMK takes the 8-bit address)
#define MCP23017_ADDR (0x20 << 1)
#define MCP23017_TIMEOUT 10 // ms
#define MCP23017_RETRY_MS 1000

// registers with IOCON.BANK = 0 (power-on default)
#define MCP_IODIRA 0x00
#define MCP_IODIRB 0x01
#define MCP_GPPUA 0x0C
#define MCP_GPIOA 0x12
#define MCP_OLATA 0x14
#define MCP_OLATB 0x15

// All rows low, GPB6/GPB7 high. With every row driven, one read of GPIOA tells
// whether any left key is down, so an idle left half costs one transfer a scan.
#define OLATB_ALL_ROWS 0xC0

static const pin_t right_rows[RIGHT_ROWS] = {GP29, GP27, GP25, GP23, GP21, GP19};
static const pin_t right_cols[RIGHT_COLS] = {GP18, GP16, GP14, GP12, GP10, GP8, GP6, GP4, GP2};

static bool     mcp_ready = false;
static uint32_t mcp_retry_timer;

static bool mcp_write(uint8_t reg, uint8_t value) {
    return i2c_write_register(MCP23017_ADDR, reg, &value, 1, MCP23017_TIMEOUT) == I2C_STATUS_SUCCESS;
}

static bool mcp_read(uint8_t reg, uint8_t *value) {
    return i2c_read_register(MCP23017_ADDR, reg, value, 1, MCP23017_TIMEOUT) == I2C_STATUS_SUCCESS;
}

static bool mcp_init(void) {
    // GPA7 and GPB7 are output-only on current MCP23017 silicon: keep them outputs.
    return mcp_write(MCP_IODIRA, LEFT_COL_MASK)     // GPA0-6 inputs, GPA7 output
           && mcp_write(MCP_GPPUA, LEFT_COL_MASK)   // pull-ups on the columns
           && mcp_write(MCP_OLATA, 0x80)            // GPA7 (output-only pin) high while idle;
                                                    // GPB7 is high too (OLATB_ALL_ROWS below)
           && mcp_write(MCP_OLATB, OLATB_ALL_ROWS)  // latch before the pins become outputs
           && mcp_write(MCP_IODIRB, 0x00);          // GPB0-7 outputs
}

static bool clear_left(matrix_row_t current_matrix[]) {
    bool changed = false;
    for (uint8_t row = 0; row < LEFT_ROWS; row++) {
        changed |= current_matrix[row] != 0;
        current_matrix[row] = 0;
    }
    return changed;
}

static bool scan_left(matrix_row_t current_matrix[]) {
    if (!mcp_ready) {
        if (timer_elapsed32(mcp_retry_timer) < MCP23017_RETRY_MS) return false;
        mcp_retry_timer = timer_read32();
        mcp_ready       = mcp_init();
        if (!mcp_ready) return clear_left(current_matrix);
#ifdef LED_MATRIX_ENABLE
        leds_reinit_left();
#endif
    }

    uint8_t port;
    if (!mcp_read(MCP_GPIOA, &port)) goto fail;

    bool any_down = (~port & LEFT_COL_MASK) != 0;
    bool was_down = false;
    for (uint8_t row = 0; row < LEFT_ROWS; row++) was_down |= current_matrix[row] != 0;
    if (!any_down && !was_down) return false;

    bool changed = false;
    for (uint8_t row = 0; row < LEFT_ROWS; row++) {
        // the I2C transfers take longer than the pins need to settle
        if (!mcp_write(MCP_OLATB, (uint8_t)~(1u << row))) goto fail;
        if (!mcp_read(MCP_GPIOA, &port)) goto fail;
        matrix_row_t cols = ~port & LEFT_COL_MASK;
        changed |= current_matrix[row] != cols;
        current_matrix[row] = cols;
    }
    if (!mcp_write(MCP_OLATB, OLATB_ALL_ROWS)) goto fail;
    return changed;

fail:
    mcp_ready       = false;
    mcp_retry_timer = timer_read32();
    return clear_left(current_matrix);
}

static bool scan_right(matrix_row_t current_matrix[]) {
    bool changed = false;
    for (uint8_t row = 0; row < RIGHT_ROWS; row++) {
        gpio_set_pin_output(right_rows[row]);
        gpio_write_pin_low(right_rows[row]);
        matrix_output_select_delay();

        matrix_row_t cols = 0;
        for (uint8_t col = 0; col < RIGHT_COLS; col++) {
            if (!gpio_read_pin(right_cols[col])) cols |= (matrix_row_t)1 << col;
        }

        gpio_set_pin_input_high(right_rows[row]);
        matrix_output_unselect_delay(row, cols != 0);

        matrix_row_t *r = &current_matrix[LEFT_ROWS + row];
        changed |= *r != cols;
        *r = cols;
    }
    return changed;
}

void matrix_init_custom(void) {
    for (uint8_t row = 0; row < RIGHT_ROWS; row++) gpio_set_pin_input_high(right_rows[row]);
    for (uint8_t col = 0; col < RIGHT_COLS; col++) gpio_set_pin_input_high(right_cols[col]);

    i2c_init();
    mcp_ready       = mcp_init();
    mcp_retry_timer = timer_read32();
}

bool matrix_scan_custom(matrix_row_t current_matrix[]) {
    bool changed = scan_left(current_matrix);
    changed |= scan_right(current_matrix);
    return changed;
}
