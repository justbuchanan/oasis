# Oasis Software

The software for this project is divided up into four subdirectories:

- esp32/ - the actual code that runs on the main control board of the terrarium.
- client/ - a command-line client program that runs on linux/macos/windows(?) for controlling the terrarium and querying its state.
- demoserver/ - a server program that runs on your computer (again linux/macos/windows(?)) that allows for developing/testing the web interface without requiring an esp32-based control board.
- terralib/ - shared code that is used by the above three programs.

## ESP32 code

> [!WARNING]
> It is possible to fry the mister circuit on this board by changing the firmware code. The mister circuit expects a ~108kHz 40% duty cycle signal from the esp32. If you instead turn it fully on, it will likely let out the magic smoke within just a few seconds.

### Initial setup

The initial project in the esp32/ directory was setup from a template:

`cargo generate esp-rs/esp-idf-template cargo`

If stuff needs updating, do one or all of the below:

```
rustup update nightly

cargo update

# manually update versions of packages by editing Cargo.toml
```

### Build a single binary

`cargo build --bin oasis` or `cargo build --bin blinky`

The firmware supports two boards. The chip that it's built for decides which one:

- version 1 (ESP32-C3): the default. `make build/code/firmware`, `make deploy-to-esp32`
- version 2 (ESP32-C6): `make build/code/firmware-v2`, `make deploy-to-esp32-v2`, or
  `MCU=esp32c6 cargo build --bin oasis --target riscv32imac-esp-espidf`
- one board with a separate driver for each LED: `make build/code/firmware-v2-oneboard`,
  `make deploy-to-esp32-v2-oneboard`, or add `--features one-board` to the command above. This board
  isn't in the repo yet. The one in `pcb/v2/oneboard` has a single LED driver and the same pins as
  the version 2 mainboard, so use the regular version 2 firmware on it.

### Re-compile when something changes using cargo-watch

`cargo-watch -x 'build --bin oasis'`

### Run oasis program

`cd esp32 && cargo run --release --bin oasis`

### Version 2 boards

The rules for these boards are in `terralib/src/board_v2.rs`:

- The lights, fan, and mister need a USB-C PD supply with 9 V or more. On a 5 V port, only Wi-Fi works.
- The lights dim when the LED board is above 55 C and are off at 70 C.
- The mister turns off if its current or voltage is abnormal.
- The enclosure doesn't have a water level sensor, so leave J10 unplugged. If one is connected, the mister stays off when the water is low.
- The speed of a 4-pin fan can be set on the web page, or with `oasis config --config-json '{"fan_speed": 0.5}'`. The lowest is 0.2.

The `hardware` field of `/state` has the readings. To try the web page's version 2 features on
your computer, run `cd demoserver && cargo run v2` (or `one-board`).

#### One board with separate LED drivers

The temperature sensor is next to LED1, so the firmware estimates how much hotter the hottest LED is
and dims the lights when that's above 65 C. They're off at 80 C. The estimate is from a thermal model
that hasn't been checked on a real board.

Each LED can be dimmed compared to the others on the web page, or with
`oasis config --config-json '{"light_levels": [1, 1, 0.5, 0, 1]}'`. The order is LED1-LED5: back
right, right, front, front left, and back left, as seen from the front.

The light in the lid shows the most important of these:

| Color | Meaning |
| --- | --- |
| red | the mister turned off because of a fault, or the LED temperature sensor doesn't work |
| amber | the USB supply can't power the lights, fan, and mister |
| blue | water is low (only with a water level sensor) |
| purple | it's hosting its own Wi-Fi network for setup |
| white | starting, or connecting to Wi-Fi |
| green | everything is ok |

#### Comparing a wet and a dry disc

Each time the mister turns on, it steps through 102-114 kHz in about 0.3 seconds and records the
driver's supply current (`ma`) and peak voltage (`vpk`) at each frequency. The result is logged, and
is in `hardware.mist_sweep` of `/state` until the mister turns on again. Nothing acts on it yet, since
no real disc has been measured.

1. With the disc wet, run the mister for a few seconds, then print the sweep:

    ```
    oasis ctl M:3
    sleep 4
    oasis state --json | jq -r '.hardware.mist_sweep | .peak_ma, .peak_hz, (.points[] | [.hz, .ma, .vpk] | @tsv)'
    ```

2. Repeat it about five times, to see how much the numbers vary on their own.
3. Take the disc out of the water, dry it, and do the same. Keep the runs short, since running dry can damage a disc.
4. Compare `peak_ma`, `peak_hz`, and how fast the current falls off on both sides of the peak. A
   number can only tell wet from dry if its wet and dry ranges don't overlap. Also try
   other water levels and temperatures, and a second disc.

In the simulation, the peak is 31.5 mA for a wet disc and 13.8 mA for a dry one, but its disc values are guesses.
If `mist_sweep` is `null`, the sweep didn't finish. The log says why if a reading was bad.

### ESP32 OTA Flashing

As of 3/29/25, the oasis program is about 1.7M in size. The total flash size of the ESP32-C3 is 4M. For ota (over-the-air updates) to work, we have to have room for _two_ versions of the app plus the nvs partition (for wifi calibration data), data partition (oasis config file), and phy_init (RF Data, not sure?). Looks like unless we can significantly reduce the size of the oasis app binary, OTA is not an option - there just isn't enough room on the flash memory.
