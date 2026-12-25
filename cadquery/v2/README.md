# v2 mechanical design

A redesign of the terrarium's enclosure. It fits the [v2 boards](../../pcb/v2), and reuses the existing optics, mister discs, and humidity sensor. **It hasn't been printed or tested yet.**

The misting system is unfinished. The one modeled here has the mister above the water, spraying down through a pipe, and is going to be replaced. Don't print the `MistCap` or `Crown` until then, and only print the `Tank` to test it for leaks.

View it in CQ-editor or build it with cq-cli. The first command exports the boards from KiCad 10. Without it, rough approximations are used instead.

```bash
make build/pcb/v2/mainboard/board.step build/pcb/v2/ledboard/board.step
cq-cli --infile cadquery/oasis.py --expression="v2_terrarium(explode=30)" --outfile build/cadquery/oasis_v2.glb
```

| File | Contents |
| --- | --- |
| `dims.py` | Shared dimensions. **Measure your glass and update it here before printing.** |
| `cover.py` | `Cover` (outer shell of the lid) and `Crown` (flush lid over the water tank) |
| `tray.py` | `Tray` (holds all of the electronics) and `SensorCap` |
| `tank.py` | `Tank` (lifts out of the lid) and `MistCap` (holds the mister and wicks) |
| `collar.py` | `Collar` (centers the lid, feet, air nozzle) and `Base` |
| `purchased.py` | Glass, fan, gasket, flap, and felt wicks |
| `boards.py` | Mainboard and LED board |
| `assembly.py` | Full assembly and `PRINTED_PARTS` |

## Purchased parts that differ from v1

- 8" x 12" glass cylinder vase, in place of the acrylic sheet and cement. The walls no longer lift off.
- 1x Noctua NF-A4x10 24V PWM fan, in place of the two blowers. It needs at least 17V to start, and the mainboard supplies 21.5V.
- 2mm and 3mm polyester or wool felt for the wicks
- 1mm silicone sheet for the gasket, 0.5mm silicone sheet for the flap
- foam or silicone cord, about 6mm, for the bumpers
- 4x M3x25 screws, which hold the whole lid together

## Printing the tank

The `Tank` is the only printed part that has to hold water. Starting settings for PETG with a 0.4mm nozzle:

- 6 perimeters, which fill the 2.5mm walls with no infill
- 0.15mm layers, 100% infill, at least 6 bottom layers
- extrusion multiplier 1.05, and a nozzle temperature 5-10C above normal
- dry filament

Test it before use: fill it up to the overflow slots and leave it on a dry paper towel for 48 hours. If it leaks, dry it and brush a coat of aquarium-safe epoxy on the inside. Keep epoxy off of the o-ring seat and out of the overflow slots.

In normal use, only fill it until the tip of the post on the floor is covered. That's about 75% full, which keeps it from spilling when the terrarium is tilted.
