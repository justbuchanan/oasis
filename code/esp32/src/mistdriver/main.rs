//! Test program for driving an ultrasonic mister at 110kHz via pwm on gpio 4.

#[cfg(not(esp32c3))]
compile_error!("This program uses the pins of version 1 boards (esp32-c3)");

use esp_idf_hal::prelude::*;
use std::thread;
use std::time::Duration;
use terrarium::mist::MistDriver;

const FREQUENCY_HZ: u32 = 110_000;

fn main() -> anyhow::Result<()> {
    // It is necessary to call this function once. Otherwise some patches to the runtime
    // implemented by esp-idf-sys might not link properly. See https://github.com/esp-rs/esp-idf-template/issues/71
    esp_idf_svc::sys::link_patches();

    // Bind the log crate to the ESP Logging facilities
    esp_idf_svc::log::EspLogger::initialize_default();

    log::info!("Hello, world!");

    let peripherals = Peripherals::take()?;
    let mut mist = MistDriver::new(
        peripherals.ledc.timer0,
        peripherals.ledc.channel0,
        // io4 is mist. io10 is led driver. io3 is fans.
        peripherals.pins.gpio4,
        FREQUENCY_HZ,
    )?;

    log::info!("Starting {FREQUENCY_HZ}Hz pwm on gpio4");
    mist.set_on(true)?;

    // // turn it off
    // mist.set_on(false)?;

    loop {
        thread::sleep(Duration::from_millis(100));
    }
}
