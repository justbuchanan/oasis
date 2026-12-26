# v2 mechanical design

A redesign of the terrarium's enclosure. It fits the [v2 boards](../../pcb/v2), and reuses the existing optics, mister discs, and humidity sensor. **It hasn't been printed or tested yet.**

The misting system is unfinished. The one modeled here has the mister above the water, spraying down through a pipe, and may be replaced. Don't print the `MistCap` until then, and only print the `Tank` to test it for leaks.

View it in CQ-editor or build it with cq-cli. The first command exports the boards from KiCad 10. Without it, rough approximations are used instead.

```bash
make build/pcb/v2/mainboard/board.step build/pcb/v2/ledboard/board.step
cq-cli --infile cadquery/oasis.py --expression="v2_terrarium(explode=30)" --outfile build/cadquery/oasis_v2.glb
```

| File | Contents |
| --- | --- |
| `dims.py` | Shared dimensions. **Measure your glass and update it here before printing.** |
| `cover.py` | `Cover` (outer shell of the lid), `Crown` (flush lid over the water tank), and `ResetPlug` |
| `tray.py` | `Tray` (holds all of the electronics) and `SensorSpacer` (holds down the humidity sensor) |
| `tank.py` | `Tank` (lifts out of the lid) and `MistCap` (holds the mister and wicks) |
| `collar.py` | `Collar` (centers the lid, feet, air nozzle, humidity sensor) and `Base` |
| `purchased.py` | Glass, fan, gasket, flaps, and felt wicks |
| `boards.py` | Mainboard and LED board |
| `assembly.py` | Full assembly and `PRINTED_PARTS` |

## Purchased parts that differ from v1

- 8" x 12" glass cylinder vase, in place of the acrylic sheet and cement. The walls no longer lift off.
- 1x Noctua NF-A4x10 24V PWM fan, in place of the two blowers. It needs at least 17V to start, and the mainboard supplies 21.5V.
- 2mm and 3mm polyester or wool felt for the wicks
- adhesive closed-cell foam tape, 1/4" wide and 1/8" thick, about 650mm, for the gasket
- 0.3mm silicone sheet for the two flaps
- foam or silicone cord, about 6mm, for the bumpers: 3 pieces, each about 75mm
- small 2-pin inline connector for the mister, with wires
- 4-pin female to female 2.54mm (dupont) cable for the humidity sensor
- right-angle USB-C cable, with the cable pointing down. A straight plug sticks out about 9-14mm from the lid.
- silicone sealant and a few small zip ties

| Screws | Use |
| --- | --- |
| 4x M3x25 | Tray to Cover |
| 4x M3x16 | fan |
| 3x M3x10 | Collar to Tray |
| 2x M3x8 | mainboard |

Sizes for the flaps:

- Fan: 46 x 16mm. Fold over the last 3mm along the top.
- Exhaust: 57 x 36mm. Punch two 4mm holes 2mm from the top edge, 36mm apart, and trim the bottom corners so they don't touch the Cover.

## Assembly

1. Put the optics in the `Tray`. Slide one side of the LED board underneath the fan's duct at an angle, then lower it and snap it into the clips.
2. Plug the cables into the bottom of the mainboard. Set it on its posts and add its two screws, which hold down the left edge.
3. Screw on the fan and hang the exhaust flap on its two pegs. Zip tie extra cable to the loops on the floor.
4. Put the humidity sensor into the `Collar` with its pins facing up, and then the `SensorSpacer`. Lay the fan's flap over the nozzle and screw the `Collar` onto the `Tray`, which clamps the flap.
5. Push the sensor's plug through the slot in the `Tray`. Everything but the mister can be tested at this point.
6. Put the mister's wires through the hole next to its shelf in the `Cover` and seal it with silicone. Leave enough wire to reach the mainboard with the `Cover` lying next to the `Tray`.
7. Plug in the mister's wires and lower the `Cover`. A peg goes into the mainboard's hole and holds the board down. Turn the lid over and add the four long screws.
8. Stick the foam tape into the groove, then tuck the ends of the bumpers through their holes.
9. Drop in the `Tank` with its tab in between the two ribs, and plug in the mister.

To work on the electronics, take out the `Tank` and only remove the four long screws. The `Collar` stays on the `Tray`.

Before lifting the lid off of the glass, take out the `Tank`: lift off the `Crown`, unplug the mister, and lift by the two bars.

## Printing

All of the parts print without supports, on a 210 x 210mm bed. The `Cover` is upside down. Turn the `Base` 45 degrees so that its cord clip is in a corner of the bed.

### Tank

The `Tank` is the only printed part that has to hold water. Starting settings for PETG with a 0.4mm nozzle:

- 6 perimeters, which fill the 2.5mm walls with no infill
- 0.15mm layers, 100% infill, at least 6 bottom layers
- extrusion multiplier 1.05, and a nozzle temperature 5-10C above normal
- dry filament

Then brush one coat of aquarium-safe epoxy on the inside, since printed walls are hard to make watertight every time. Keep epoxy off of the o-ring seat and out of the overflow slots.

Test it before use: fill it up to the overflow slots and leave it on a dry paper towel for 48 hours.

In normal use, only fill it until the tip of the post on the floor is covered. That's about 140mL or 75% full, which keeps it from spilling when the terrarium is tilted by up to 25 degrees.

## Not decided yet

- where the water is stored, and how the mister gets it
- whether the fan should mostly stir the air inside or replace it. Running it at full speed dries the terrarium faster than the v1 blowers. If it's only for stirring, the exhaust can be partly blocked.
- the LEDs may get hot when the fan is off, so the firmware needs to dim them based on their temperature sensor. That hasn't been written.
