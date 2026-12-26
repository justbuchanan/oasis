// Driver for the ultrasonic mister.
//
// !WARNING!
//
// It is possible to fry the mist driver circuit by making changes to the code
// in this file. The mist driver circuit expects a 40% duty cycle ~108kHz
// signal from gpio4 of the esp32 (gpio10 on version 2 boards). If you instead
// turn that pin fully on, the mist driver mosfet will likely let out the magic
// smoke in a matter of several seconds. The duty cycle and frequency can be
// adjusted to different values, just don't turn the pin *fully on* for very long.
//
// !WARNING!

use esp_idf_hal::delay::Ets;
use esp_idf_hal::gpio::OutputPin;
use esp_idf_hal::ledc::{config::TimerConfig, LedcDriver, LedcTimerDriver, CHANNEL0, TIMER0};
use esp_idf_hal::peripheral::Peripheral;
use esp_idf_hal::sys::{esp, ledc_mode_t_LEDC_LOW_SPEED_MODE, ledc_stop, EspError};
use esp_idf_hal::units::Hertz;
use terralib::config::clamp_mist_frequency_hz;

const DUTY_PERCENT: u32 = 40;

// Time between soft start steps. The hardware applies a new duty at the start
// of the next pwm period (<10us), so this has to be longer than one period for
// every step to reach the pin.
const SOFT_START_STEP_US: u32 = 20;

pub struct MistDriver<'a> {
    // note: fields drop in order. The channel has to stop before its timer.
    channel: LedcDriver<'a>,
    timer: LedcTimerDriver<'a, TIMER0>,
    frequency_hz: u32,
    on: bool,
}

impl<'a> MistDriver<'a> {
    // The mister is off until set_on(true) is called.
    pub fn new(
        timer: TIMER0,
        channel: CHANNEL0,
        pin: impl Peripheral<P = impl OutputPin> + 'a,
        frequency_hz: u32,
    ) -> Result<Self, EspError> {
        let frequency_hz = clamp_mist_frequency_hz(frequency_hz);
        // At the default 8 bit resolution, the timer can hit any frequency in
        // the allowed range to within 0.1kHz.
        let timer =
            LedcTimerDriver::new(timer, &TimerConfig::new().frequency(Hertz(frequency_hz)))?;
        let mut channel = LedcDriver::new(channel, &timer, pin)?;
        channel.set_duty(0)?;
        Ok(Self {
            channel,
            timer,
            frequency_hz,
            on: false,
        })
    }

    // Does nothing if the mister is already in the requested state, so it's ok
    // to call this repeatedly.
    pub fn set_on(&mut self, on: bool) -> Result<(), EspError> {
        if on == self.on {
            return Ok(());
        }
        // self.on only becomes false once the pin is known to be off, so a
        // failed turn-off gets retried on the next call.
        self.on = true;
        let result = if on { self.soft_start() } else { Ok(()) };
        if !on || result.is_err() {
            self.force_off()?;
            self.on = false;
        }
        result
    }

    pub fn is_on(&self) -> bool {
        self.on
    }

    // Safe to call while the mister is on. Only the timer's clock divider
    // changes: the pwm keeps running and the duty cycle stays the same.
    pub fn set_frequency(&mut self, frequency_hz: u32) -> Result<(), EspError> {
        let frequency_hz = clamp_mist_frequency_hz(frequency_hz);
        self.timer.set_frequency(Hertz(frequency_hz))?;
        self.frequency_hz = frequency_hz;
        Ok(())
    }

    pub fn frequency_hz(&self) -> u32 {
        self.frequency_hz
    }

    // Ramp up to full duty over ~2ms. Going straight there causes a voltage
    // spike on the mosfet, because the disc takes some cycles to start
    // vibrating and absorbing energy.
    fn soft_start(&mut self) -> Result<(), EspError> {
        let target = self.channel.get_max_duty() * DUTY_PERCENT / 100;
        for duty in 1..=target {
            self.channel.set_duty(duty)?;
            Ets::delay_us(SOFT_START_STEP_US);
        }
        Ok(())
    }

    // Drive the pin low.
    fn force_off(&mut self) -> Result<(), EspError> {
        self.channel.set_duty(0).or_else(|_| {
            // Fall back to disconnecting the pwm, with the pin idling low.
            esp!(unsafe {
                ledc_stop(
                    ledc_mode_t_LEDC_LOW_SPEED_MODE,
                    self.channel.channel(),
                    /*idle_level*/ 0,
                )
            })
        })
    }
}
