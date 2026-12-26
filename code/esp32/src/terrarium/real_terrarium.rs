// This module implements the 'Terrarium' interface for terrariums with a version 1
// board (esp32-c3). It initializes and controls all of the hardware including the
// led driver, mist driver, fan driver, and sht30 temperature+humidity sensor.
//
// !WARNING! Turning gpio4 fully on will fry the mist driver circuit. See mist.rs.

use crate::mist::MistDriver;
use crate::sensors::Sensors;
use esp_idf_hal::gpio;
use esp_idf_hal::gpio::PinDriver;
use esp_idf_hal::i2c::I2C0;
use esp_idf_hal::ledc::{config::TimerConfig, LedcDriver, LedcTimerDriver, LEDC};
use esp_idf_hal::sys::EspError;
use esp_idf_hal::temp_sensor::TempSensor;
use esp_idf_hal::units::*;
use terralib::config::MIST_FREQUENCY_DEFAULT_HZ;
use terralib::terrarium::Terrarium;
use terralib::types::SensorValues;

// value from 0 to 1 indicating the limit for led power. This is here to prevent
// the leds from being on too high and causing issues with overheating.
const LED_MAX: f32 = 0.8;

pub struct RealTerrarium<'a> {
    mist: MistDriver<'a>,
    led_channel: LedcDriver<'a>,
    // note: when using ledc fade features, get_duty() doesn't return the right thing, so we record it here.
    led_target: f32,
    fan_output: PinDriver<'a, gpio::Gpio3, gpio::Output>,
    sensors: Sensors<'a>,
}

impl<'a> RealTerrarium<'a> {
    pub fn new(
        ledc: LEDC,
        sda: gpio::Gpio0,
        scl: gpio::Gpio1,
        mist_pin: gpio::Gpio4,
        fan_pin: gpio::Gpio3,
        led_pin: gpio::Gpio10,
        i2c: I2C0,
        temp_sensor: TempSensor,
    ) -> anyhow::Result<RealTerrarium<'a>, EspError> {
        // setup mister
        let mist = MistDriver::new(
            ledc.timer0,
            ledc.channel0,
            mist_pin,
            MIST_FREQUENCY_DEFAULT_HZ,
        )?;

        // setup led driver
        let mut led_channel = LedcDriver::new(
            ledc.channel1,
            LedcTimerDriver::new(ledc.timer1, &TimerConfig::new().frequency(30.kHz().into()))?,
            led_pin,
        )?;
        led_channel.set_duty(0)?;

        // setup fans
        let mut fan_output = PinDriver::output(fan_pin)?;
        fan_output.set_low()?;

        let sensors = Sensors::new(i2c, sda, scl, temp_sensor)?;

        let led_target = 0.0;
        Ok(Self {
            mist,
            led_channel,
            led_target,
            fan_output,
            sensors,
        })
    }
}

impl<'a> Terrarium for RealTerrarium<'a> {
    fn set_lights(&mut self, val: f32) {
        self.set_lights_with_fade(val, 0);
    }

    // TODO: implement an async version of this that continues when the fade is done
    fn set_lights_with_fade(&mut self, val: f32, fade_ms: i32) {
        self.led_target = val;
        let duty = (LED_MAX * val * (self.led_channel.get_max_duty() as f32)) as u32;

        // TODO: consider changing the Terrarium trait to return errors
        if fade_ms > 0 {
            if let Err(err) = self.led_channel.fade_with_time(duty, fade_ms, false) {
                log::error!("Error fading leds: {err}");
            }
        } else if let Err(err) = self.led_channel.set_duty(duty) {
            log::error!("Error setting led duty cycle: {err}");
        }
    }

    fn get_lights(&self) -> f32 {
        self.led_target
    }

    fn set_mist(&mut self, on: bool) {
        // TODO: consider changing the Terrarium trait to return errors
        if let Err(err) = self.mist.set_on(on) {
            log::error!("Error turning mister on/off: {err}");
        }
    }

    fn get_mist(&self) -> bool {
        self.mist.is_on()
    }

    fn set_mist_frequency(&mut self, hz: u32) {
        // TODO: consider changing the Terrarium trait to return errors
        if let Err(err) = self.mist.set_frequency(hz) {
            log::error!("Error setting mister frequency: {err}");
        }
    }

    fn get_mist_frequency(&self) -> u32 {
        self.mist.frequency_hz()
    }

    fn set_fans(&mut self, on: bool) {
        let level = gpio::Level::from(on);
        if let Err(err) = self.fan_output.set_level(level) {
            log::error!("Error setting fan level: {err}");
        }
    }

    fn get_fans(&self) -> bool {
        self.fan_output.is_set_high()
    }

    fn read_sensors(&mut self) -> Option<SensorValues> {
        self.sensors.read_sensors()
    }

    fn read_cpu_temp(&mut self) -> Option<f32> {
        self.sensors.read_cpu_temp()
    }
}
