# Version 2 boards

Not built or tested yet. The disc values used in the simulation are estimates.

- `mainboard/`: ESP32-C6 controller. Powered by USB-C (PD, 15 V).
  A 5 V port runs and flashes the controller, but not the light, fans, or disc.
- `ledboard/`: aluminum ring with five LEDs and a temperature sensor.
- `oneboard/`: alternative to those two, with everything on one board. See below.
- `sim/disc_driver.py`: ngspice model of the disc driver, for normal and fault cases.
- `fab.py`: exports `gerbers.zip`, `bom.csv`, and `pos.csv` for JLCPCB.

`make pcb-v2` builds everything into `build/pcb/v2/`. It needs KiCad 10, and the
`pcb/Fabrication-Toolkit` submodule for its table of part rotations. `nix develop .#pcb`
gives a shell with the right versions.

## Pins

| GPIO | Net | Use |
| --- | --- | --- |
| 0 | VIN_SENSE | input voltage x 0.130 |
| 1 | LED_TEMP | thermistor on the LED board |
| 2 | DISC_VPK | peak drain voltage x 0.0230 |
| 3 | DISC_I | disc driver current x 20 V/A |
| 4, 5 | PD_SDA, PD_SCL | HUSB238 USB PD controller, address 0x08 |
| 6 | WATER | water level input |
| 7 | HV_EN | turns on the 21.5 V supply |
| 9 | BUTTON | button, also the boot strap |
| 10 | DISC_PWM | disc drive, 102-114 kHz, 40% duty |
| 11 | LED_PWM | LED dimming |
| 12, 13 | USB | programming |
| 18 | FAN_EN | fan supply |
| 19, 20 | FAN_PWM, FAN_TACH | 4-pin fan |
| 21 | STATUS_LED | status LED |
| 22, 23 | SDA, SCL | sensors |

## One board

`oneboard/` has the same circuit and pins as the mainboard and ledboard together, without
the cable between them. LEDs are on the bottom and everything else is on top. The LED
current is 0.51 A, set by R19.

It stays cool with seven heat sinks (HS1-HS7, XSD683-022), 2 oz copper, and ground vias
under the LEDs. Calculated temperatures in a 25 C room, +/- 15 C, not measured:

| | LED board | LED chip | ESP32 | hottest converter |
| --- | --- | --- | --- | --- |
| as designed | 56 | 68 | 54 | 55 |
| slow airflow | 63 | 74 | 61 | 61 |
| slow airflow, 35 C room | 73 | 84 | 71 | 71 |
| 1 oz copper | 60 | 71 | 55 | 57 |
| no heat sinks | 66 | 78 | 61 | 63 |

Order it with:

- 4 layers, 1.6 mm, 2 oz outer copper, 0.5 oz inner copper
- plugged vias, so solder doesn't drain through the ones under the LEDs
- standard assembly on both sides. The heat sinks' pins are through-hole.

Five assembled boards were quoted at $386 before shipping and tax in December 2026. 1 oz
copper saves $41.

Rotations were checked in JLCPCB's preview, except for the LEDs, which it has no model
for. Ask JLCPCB to confirm that their cathodes match the `-` marks on the board.
