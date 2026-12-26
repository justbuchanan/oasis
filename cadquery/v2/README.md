# v2 mechanical design

A redesign of the terrarium's enclosure. It fits the [v2 boards](../../pcb/v2), and reuses the existing optics, mister discs, and humidity sensor. **It hasn't been printed or tested yet.**

The mister sits above the water in the lid. Felt wicks bring water up to it, and it sprays down through a pipe. Test the mister with a wick on a bench before printing the rest, since that's the part most likely to need changes.

View it in CQ-editor or build it with cq-cli. The first command exports the boards from KiCad 10. Without it, rough approximations are used instead.

```bash
make build/pcb/v2/mainboard/board.step build/pcb/v2/ledboard/board.step
cq-cli --infile cadquery/oasis.py --expression="v2_terrarium(explode=30)" --outfile build/cadquery/oasis_v2.glb
```

| File | Contents |
| --- | --- |
| `dims.py` | Shared dimensions |
| `cover.py` | `Cover` (outer shell of the lid) and `Crown` (flush lid over the water tank) |
| `tray.py` | `Tray` (holds all of the electronics), `ExhaustFlap`, and `SensorSpacer` (holds down the humidity sensor) |
| `tank.py` | `Tank` (lifts out of the lid) and `MistCap` (holds the mister and wicks) |
| `collar.py` | `Collar` (keeps the lid in place, feet, air jets, humidity sensor), `Base`, `FalseBottomBase`, and `FalseBottomGrate` |
| `purchased.py` | Glass, fan, gasket, and felt wicks |
| `boards.py` | Mainboard, LED board, and the version with everything on one board |
| `oneboard.py` | `Tray` and `Cover` for the one-board version |
| `templates.py` | Full-size cutting templates for the wicks |
| `assembly.py` | Full assembly and `PRINTED_PARTS` |

## One board

`v2_terrarium(one_board=True)` shows the version with the LEDs and electronics on [one board](../../pcb/v2/README.md#one-board). Print the `Tray` and `Cover` from `ONE_BOARD_PRINTED_PARTS`. The other parts are the same. Export its board with `make build/pcb/v2/oneboard/board.step`.

The board is held by four clips, one M3x6 screw at the back, and three posts underneath. It drops straight in from the top. The USB-C port is lower than on the mainboard.

There's a holder at the front for a round WS2812B board, up to 10.2mm across and 3.5mm thick. It shows the status through the slots in the `Cover`. The board in the repo doesn't have a plug for it yet, so leave it empty. Slide it in from the top with the LED facing out and the wires in the back. The `Cover` keeps it from coming out.

## Purchased parts that differ from v1

- 8" x 12" glass cylinder vase, in place of the acrylic sheet and cement. The walls no longer lift off. See below for which ones fit.
- 1x Noctua NF-A4x10 24V PWM fan, in place of the two blowers. It needs at least 17V to start, and the mainboard supplies 21.5V.
- 2mm and 3mm polyester or wool felt for the wicks
- optional: soft adhesive foam or sponge rubber weatherstrip, 1/4" wide and 1/8" thick, about 700mm, for the gasket. The lid only weighs about 750g, so stiff foam won't seal against uneven glass. Without it, the lid sits about 3mm lower, more humidity escapes, and the inside of the glass has to be at least 189mm across.
- optional: ten 14x14x6mm stick-on heatsinks for the back of the LED board. Only add these if the LEDs get hot enough that the firmware dims them.
- small 2-pin inline connector for the mister, with wires
- 4-pin JST PH cable for the LED board, about 150mm, with a plug on each end and the pins connected in the same order
- 4-pin female to female 2.54mm (dupont) cable for the humidity sensor. The mainboard's pins are GND, SCL, SDA, 3V3. Most sensor boards have a different order, so move the wires in one of the plugs to match the labels.
- right-angle USB-C cable, with the cable pointing down. The end can extend up to 24mm below the middle of the port. A straight plug fits too, but sticks out about 9-14mm from the lid.
- silicone sealant

| Screws | Use |
| --- | --- |
| 4x M3x25 | Tray to Cover |
| 3x M3x10 | Collar to Tray |
| 1x M3x10 | mainboard |

Make cutting templates for the wicks with this command. Print it at 100% scale.

```bash
python cadquery/v2/templates.py build/cadquery/v2_templates.svg
```

### Which glass fits

These vases are hand-blown, so measure yours at the rim. The lid fits without any changes if the outside is 197-203mm across and the inside is 185-196mm. The `Collar` is a plain ring that fits loosely inside, so center the lid by eye. For a closer fit, set `collar_r` in `dims.py` to about 1mm less than the inside radius of your glass.

The glass has no drain, so extra water needs somewhere to go. Either put a layer of clay pebbles under the soil, or print the false bottom. It's two pieces:

1. Put the `FalseBottomBase` in the glass with its posts pointing up, and fill the space around them with charcoal or pebbles. Keep the tops of the posts clear.
2. Stand a 1/4" tube on the bottom, at the back. Water can be drawn out of it with a syringe.
3. Slide the `FalseBottomGrate` over the tube and push it onto the posts. Cover it with mesh or sphagnum moss to keep soil out.

## Air

The fan pushes a small amount of room air through four 5mm holes that point down along the glass. The jets drag the air inside along with them, so they stir about 15 times more air than they add. This clears fog off of the glass without drying everything out: about 9mL of water per hour at full speed, compared to about 29mL if the fan's air wasn't restricted. The fan only ever touches dry room air. Extra air leaves through the exhaust, on the opposite side.

These numbers are calculated and haven't been tested. If it clears the glass too slowly, make `jet_r` in `collar.py` bigger.

The fan isn't needed to cool the LEDs.

## Assembly

1. Put the optics in the `Tray`. Plug the cable into the LED board, turn the board so that its connector is between the exhaust and the post with the mainboard's screw hole, and snap it into the clips.
2. Slide the fan into its slot, blowing away from the middle. The arrows on its frame show the direction. Wrap the extra cable around the two posts next to it.
3. Plug the cables into the bottom of the mainboard. Set it on its posts and add its screw, next to the USB port. Wrap extra cable around the two posts with wide tops underneath.
4. Drop the exhaust flap's pins into the slots on top of its two posts. It should swing freely.
5. Put the humidity sensor into the `Collar` with its pins facing up, and then the `SensorSpacer`. Screw the `Collar` onto the `Tray`.
6. Push the sensor's plug through the slot in the `Tray`, and check that GND and 3V3 line up. Everything but the mister can be tested at this point.
7. Put the mister's cable through the hole next to its shelf in the `Cover` and seal it with silicone. The mainboard's end is a 2-pin JST PH plug, which fits through. Leave enough wire to reach the mainboard with the `Cover` lying next to the `Tray`.
8. Plug in the mister's cable and lower the `Cover`. A peg goes into the mainboard's other hole and holds the board down. Turn the lid over and add the four long screws.
9. If you're using foam tape, stick it inside of the lip on the bottom of the `Cover`.
10. Drop in the `Tank` with its tab in between the two ribs, and plug in the mister. Put on the `Crown` with its grip at the front. It won't sit flat if its grip is over the tab or the wires.

To work on the electronics, take out the `Tank` and only remove the four long screws. The `Collar` stays on the `Tray`.

Before lifting the lid off of the glass, take out the `Tank`: lift off the `Crown`, unplug the mister, and lift by the neck. The underside of the lid gets wet from the mist, so set it down on a plate.

## Printing

All of the parts print without supports, on a 210 x 210mm bed. The `Cover`, `Crown`, `Collar`, `MistCap`, and `FalseBottomGrate` are upside down. Print the `ExhaustFlap` with 0.2mm layers. Turn the `Base` 45 degrees so that its cord clip is in a corner of the bed.

### Tank

The `Tank` is the only printed part that has to hold water. Starting settings for PETG with a 0.4mm nozzle:

- 6 perimeters, which fill the 2.5mm walls with no infill
- 0.15mm layers, 100% infill, at least 6 bottom layers
- extrusion multiplier 1.05, and a nozzle temperature 5-10C above normal
- dry filament

Then brush one coat of aquarium-safe epoxy on the inside, up to where the walls start to slope in, since printed walls are hard to make watertight every time. Keep epoxy off of the o-ring seat and out of the overflow slots.

Test it before use: fill it up to the overflow slots and leave it on a dry paper towel for 48 hours.

In normal use, only fill it until the tip of the post on the floor is covered, which is about 130mL. Pour slowly into the neck, next to the `MistCap`. If it's overfilled, water runs down the chimney and into the terrarium before it reaches the mister.

The sloped top keeps water in when the terrarium is tilted. These are calculated from the model for a steady tilt, starting at the fill mark. Sudden movements can spill more.

| Tilt | Spilled |
| --- | --- |
| 30 degrees | none |
| 35 degrees | 6mL |
| 45 degrees | 32mL |

Spilled water runs back into the terrarium while it's close to upright.

## Not decided yet

- how to tell when the mister is dry. The plan is to use the current that the mister draws, but that needs measurements from a real board. See [code/README.md](../../code/README.md).
