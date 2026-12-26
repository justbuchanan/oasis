# Version 2 boards

Not built or tested yet. The disc values used in the simulation are estimates.

- `mainboard/`: ESP32-C6 controller. Powered by USB-C (PD, 15 V).
  A 5 V port runs and flashes the controller, but not the light, fans, or disc.
- `ledboard/`: aluminum ring with five LEDs and a temperature sensor.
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
