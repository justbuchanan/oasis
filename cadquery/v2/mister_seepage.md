# Mister seepage: findings

In v1, water sometimes seeps through the mister disc while it's off and hangs from it as a droplet. The disc can't make mist until the droplet is dabbed off by hand.

**Conclusion:** the cause is having the disc below the water. The recommended fix is to mount it above the water and feed it with a wick.

**Confidence:** this is based on the v1 CAD, firmware, schematic, and build photos, plus calculations. The only physical test so far is the plug test below. Published sources and disc datasheets haven't been checked.

## Cause

- **Water pressure:** about 30mm of water sits on the disc, which is about 300 Pa.
- **Dry disc:** surface tension in a 4µm hole can hold back up to about 72,000 Pa, so a truly dry face shouldn't leak.
- **Wet disc:** leftover mist or condensation joins the holes together on the outside, and that barrier is gone. Water then flows for as long as there's pressure behind it. The estimate is up to 0.06 mL/min.
- **Why the mist stops:** the droplet adds mass to the disc and covers the outlets of the holes. More drive power may not help.
- **Cover:** the v1 mister cover has a 10mm bore with a 2.8mm lip below the disc, which can hold a droplet in place.

### Ruled out: warm air in the sealed tank

The tank plug has an o-ring, so air that's warmed by the LEDs could push water out through the disc. But the disc still drips with the plug removed, so this isn't the main cause. Removing the plug doesn't remove the pressure from the water itself.

## Hole size

Smaller holes slow the seepage but don't stop it. They also make less mist and clog more easily.

| Hole size | Estimated seepage, compared to 4µm |
| --- | --- |
| 10µm | 13x |
| 8µm | 7x |
| 5µm | 1.9x |
| 4µm | 1x |
| 3µm | 0.4x |
| 2µm | about 0.1x |

The website says that our discs have ~4µm holes, but this hasn't been confirmed. If they're really 8-10µm, a 3-4µm disc would slow the drip a lot.

## Options

| Option | Result |
| --- | --- |
| Disc above the water, fed by a wick | **Recommended.** Removes the pressure, with no moving parts. |
| Disc with smaller holes | Slower drip, same problem. |
| Water-repellent coating on the disc | Rejected: likely to wear off. |
| Short mist pulses to clear the disc | Rejected: unlikely to prevent a droplet or remove one. |
| Valve between the tank and disc | Rejected: too much extra complexity. |
| Wick in the mister cover to pull droplets away | Not recommended: manages the drip instead of stopping it, and could slowly drain the tank. |

## What this means for v2

The `Tank` and `MistCap` modeled here already work this way: felt wicks feed a disc on top of a chimney, and it sprays down into the terrarium. The [README](README.md) says that this system will be replaced. **Whatever replaces it should also keep the disc above the highest water level.**

With the current dimensions:

- The disc is 8mm above the highest water level and about 44mm above the tank floor. Water at the disc is under slight suction, about 80 to 430 Pa, instead of pressure.
- That's far too little to pull air in through wet 4µm holes.
- The tank has to stay vented, or a vacuum will build up as it empties.

Risks to test:

- **Mist hitting the chimney:** it's about 44mm long and only 12.4mm wide near the disc. Mist that hits the walls will drip instead of spreading out.
- **Wick pressure:** pressing too hard on the disc will damp its vibration.
- **Wick flow:** it has to keep up with the mister when the tank is nearly empty.
- **Wick life:** felt will collect minerals and need replacing. Distilled or RO water will help.

## Tests to do

1. **Find where the v1 drip starts.** Dry the disc and cover, leave the mister off, and watch. If water shows up at the rim first, the o-ring is leaking and the disc's holes aren't the source.
2. **Try a wick on the bench.** Hold a disc face down, 44mm above the water in a cup, with a wet felt wick lightly touching its back. Keep the same side facing the water as in v1. Run it for 60 seconds and compare the mist to v1.
3. **Leave it overnight,** then turn it on again. It passes if there's no droplet and it mists right away.
4. **Repeat with a printed chimney** to see how much mist the walls catch.

## Assumptions

- Water at room temperature, with a surface tension of 0.072 N/m.
- Seepage is for 1000 holes at 300 Pa, each tapering from 40µm to the listed size through 50µm of metal. The hole count and shape are guesses, so the comparison between sizes is more reliable than the 0.06 mL/min figure.
