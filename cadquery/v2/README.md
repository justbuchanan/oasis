# v2 mechanical design

A redesign of the terrarium's enclosure. It reuses the existing mainboard, LED board, optics, mister discs, and humidity sensor. **It hasn't been printed or tested yet.**

The misting system is unfinished. The one modeled here has the mister above the water, spraying down through a pipe, and is going to be replaced. Don't print the `Tank`, `MistCap`, or `Crown` until then.

View it in CQ-editor or build it with cq-cli:

```bash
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
| `assembly.py` | Full assembly and `PRINTED_PARTS` |

## Purchased parts that differ from v1

- 8" x 12" glass cylinder vase, in place of the acrylic sheet and cement. The walls no longer lift off.
- 1x Noctua NF-A4x10 24V PWM fan, in place of the two blowers. It needs at least 17V to start, and the power supply is 18V.
- 2mm and 3mm polyester or wool felt for the wicks
- 1mm silicone sheet for the gasket, 0.5mm silicone sheet for the flap
- foam or silicone cord, about 6mm, for the bumpers
- 4x M3x25 screws, which hold the whole lid together
