# Custom matrix: right half on the RP2040, left half through the MCP23017
SRC += matrix.c
# LED driver: leds.c on top of QMK's IS31FL3733 code (see leds.c for why)
SRC += leds.c is31fl3733-mono.c
COMMON_VPATH += $(DRIVER_PATH)/led/issi
I2C_DRIVER_REQUIRED = yes
