use esp_idf_hal::prelude::*;
use std::time::{Duration, Instant};
use terralib::terrarium::{print_terrarium_info, Terrarium};
use terrarium::real_terrarium::RealTerrarium;

fn main() -> anyhow::Result<()> {
    // It is necessary to call this function once. Otherwise some patches to the runtime
    // implemented by esp-idf-sys might not link properly. See https://github.com/esp-rs/esp-idf-template/issues/71
    esp_idf_svc::sys::link_patches();

    // Initialize logging to stdout.
    esp_idf_svc::log::EspLogger::initialize_default();

    log::info!("Hardware test starting...");

    let peripherals = Peripherals::take()?;

    #[cfg(esp32c3)]
    let mut terrarium = RealTerrarium::new(
        peripherals.ledc,
        peripherals.pins.gpio0,
        peripherals.pins.gpio1,
        peripherals.pins.gpio4,
        peripherals.pins.gpio3,
        peripherals.pins.gpio10,
        peripherals.i2c0,
        peripherals.temp_sensor,
    )?;
    #[cfg(esp32c6)]
    let mut terrarium = RealTerrarium::new(
        peripherals.ledc,
        peripherals.adc1,
        peripherals.pcnt0,
        peripherals.i2c0,
        peripherals.temp_sensor,
        terrarium::real_terrarium::Pins {
            vin_sense: peripherals.pins.gpio0,
            led_temp: peripherals.pins.gpio1,
            disc_vpk: peripherals.pins.gpio2,
            disc_i: peripherals.pins.gpio3,
            #[cfg(not(feature = "one-board"))]
            pd_sda: peripherals.pins.gpio4,
            #[cfg(not(feature = "one-board"))]
            pd_scl: peripherals.pins.gpio5,
            water: peripherals.pins.gpio6,
            hv_en: peripherals.pins.gpio7,
            disc_pwm: peripherals.pins.gpio10,
            #[cfg(not(feature = "one-board"))]
            led_pwm: [peripherals.pins.gpio11.into()],
            #[cfg(feature = "one-board")]
            led_pwm: [
                peripherals.pins.gpio11.into(),
                peripherals.pins.gpio4.into(),
                peripherals.pins.gpio5.into(),
                peripherals.pins.gpio15.into(),
                peripherals.pins.gpio17.into(),
            ],
            fan_en: peripherals.pins.gpio18,
            fan_pwm: peripherals.pins.gpio19,
            fan_tach: peripherals.pins.gpio20,
            sda: peripherals.pins.gpio22,
            scl: peripherals.pins.gpio23,
        },
    )?;
    print_terrarium_info(&mut terrarium);

    loop {
        terrarium.set_lights(0.5);
        run(&mut terrarium, Duration::from_secs(2));
        terrarium.set_lights(1.0);
        run(&mut terrarium, Duration::from_secs(2));
        terrarium.set_lights(0.0);
        run(&mut terrarium, Duration::from_secs(2));

        terrarium.set_fans(true);
        run(&mut terrarium, Duration::from_secs(2));
        terrarium.set_fans(false);
        run(&mut terrarium, Duration::from_secs(2));

        terrarium.set_mist(true);
        run(&mut terrarium, Duration::from_secs(2));
        terrarium.set_mist(false);
        run(&mut terrarium, Duration::from_secs(2));

        print_terrarium_info(&mut terrarium);
    }
}

// Like sleep, but keeps the terrarium updated.
fn run(terrarium: &mut RealTerrarium, duration: Duration) {
    let start = Instant::now();
    while start.elapsed() < duration {
        terrarium.update();
        std::thread::sleep(Duration::from_millis(10));
    }
}
