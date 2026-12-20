# Footprint sources

These footprints are unmodified copies from the official KiCad footprint library
(https://gitlab.com/kicad/libraries/kicad-footprints, branch master), downloaded
2026-12-16. `scripts/gen_kicad.py` reads them and mounts them on the back of the
board.

| File | Library | Used for |
| --- | --- | --- |
| QFN-56-1EP_7x7mm_P0.4mm_EP3.2x3.2mm.kicad_mod | Package_DFN_QFN | RP2040 |
| QFN-48-1EP_6x6mm_P0.4mm_EP4.2x4.2mm.kicad_mod | Package_DFN_QFN | IS31FL3733-QF |
| SSOP-28_5.3x10.2mm_P0.65mm.kicad_mod | Package_SO | MCP23017-x/SS |
| SOIC-8_5.3x5.3mm_P1.27mm.kicad_mod | Package_SO | W25Q128JVS flash |
| SOT-23-5.kicad_mod | Package_TO_SOT_SMD | ME6211C33M5G-N regulator (AP2112K-3.3 pinout) |
| SOT-23-6.kicad_mod | Package_TO_SOT_SMD | USBLC6-2SC6 ESD protection |
| Crystal_SMD_3225-4Pin_3.2x2.5mm.kicad_mod | Crystal | 12 MHz crystal |
| USB_C_Receptacle_HRO_TYPE-C-31-M-12.kicad_mod | Connector_USB | USB-C receptacles: J1 to the computer, J2/J3 link between the halves |
| SW_Push_1P1T_NO_CK_KMR2.kicad_mod | Button_Switch_SMD | BOOTSEL and RESET buttons |
| TestPoint_Pad_D1.0mm.kicad_mod | TestPoint | SWD test pads |
| Fuse_1206_3216Metric.kicad_mod | Fuse | USB PTC fuse |
| C_0402_1005Metric.kicad_mod, C_0805_2012Metric.kicad_mod | Capacitor_SMD | Capacitors |
| R_0402_1005Metric.kicad_mod | Resistor_SMD | Resistors |

The KiCad libraries are licensed CC-BY-SA 4.0 with an exception that lets you
use them in your own designs without restriction; see
https://www.kicad.org/libraries/license/.

Pin names for the net assignment come from the matching KiCad symbols
(MCU_RaspberryPi:RP2040, Driver_LED:IS31FL3733-QF,
Interface_Expansion:MCP23017x-x-SO, Memory_Flash:W25Q32JVSS (parent of
W25Q128JVS), Regulator_Linear:AP2204K-1.5 (parent of AP2112K-3.3),
Power_Protection:USBLC6-2P6 (parent of USBLC6-2SC6), Device:Crystal_GND24).
