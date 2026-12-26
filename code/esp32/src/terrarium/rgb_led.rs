// Driver for the status light in the lid of one-board terrariums, a single WS2812B
// or SK6812.

use esp_idf_hal::gpio::OutputPin;
use esp_idf_hal::peripheral::Peripheral;
use esp_idf_hal::rmt::{
    config::TransmitConfig, FixedLengthSignal, PinState, Pulse, RmtChannel, TxRmtDriver,
};
use esp_idf_hal::sys::EspError;
use std::time::Duration;
use terralib::status_light::Rgb;

// (high, low) times in ns of each bit. These are in range for both types of LED.
const ZERO_NS: (u64, u64) = (350, 850);
const ONE_NS: (u64, u64) = (700, 600);

pub struct RgbLed<'a> {
    tx: TxRmtDriver<'a>,
}

impl<'a> RgbLed<'a> {
    pub fn new<C: RmtChannel>(
        channel: impl Peripheral<P = C> + 'a,
        pin: impl Peripheral<P = impl OutputPin> + 'a,
    ) -> Result<Self, EspError> {
        let config = TransmitConfig::new().clock_divider(1);
        Ok(Self {
            tx: TxRmtDriver::new(channel, pin, &config)?,
        })
    }

    // The LED keeps its color until the next call. Calls have to be at least 0.3 ms
    // apart.
    pub fn set(&mut self, color: Rgb) -> Result<(), EspError> {
        let clock = self.tx.counter_clock()?;
        let bit = |(high, low)| -> Result<(Pulse, Pulse), EspError> {
            let pulse =
                |state, ns| Pulse::new_with_duration(clock, state, &Duration::from_nanos(ns));
            Ok((pulse(PinState::High, high)?, pulse(PinState::Low, low)?))
        };
        let (zero, one) = (bit(ZERO_NS)?, bit(ONE_NS)?);
        let bits = u32::from_be_bytes([0, color.g, color.r, color.b]);
        let mut signal = FixedLengthSignal::<24>::new();
        for i in 0..24 {
            let is_one = bits >> (23 - i) & 1 == 1;
            signal.set(i, if is_one { &one } else { &zero })?;
        }
        self.tx.start_blocking(&signal)
    }
}
