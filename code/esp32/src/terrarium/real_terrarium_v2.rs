// This module implements the 'Terrarium' interface for terrariums with a version 2
// board (esp32-c6). It only reads inputs and sets outputs. The decisions are made
// in terralib::board_v2, which can be tested on a pc.
//
// !WARNING! Don't turn gpio10 (disc_pwm) fully on. See mist.rs.

#[cfg(feature = "one-board")]
use crate::mcpwm::McpwmOutput;
use crate::mist::MistDriver;
use crate::sensors::Sensors;
use esp_idf_hal::adc::{
    attenuation,
    oneshot::{
        config::{AdcChannelConfig, Calibration},
        AdcChannelDriver, AdcDriver,
    },
    ADC1,
};
use esp_idf_hal::delay::TickType;
use esp_idf_hal::gpio::{self, ADCPin, AnyOutputPin, InputPin, OutputPin, PinDriver};
use esp_idf_hal::i2c::{I2cConfig, I2cDriver, I2C0};
use esp_idf_hal::ledc::{
    config::{Resolution, TimerConfig},
    LedcDriver, LedcTimerDriver, LEDC,
};
use esp_idf_hal::pcnt::{
    PcntChannel, PcntChannelConfig, PcntControlMode, PcntCountMode, PcntDriver, PinIndex, PCNT0,
};
use esp_idf_hal::peripheral::Peripheral;
use esp_idf_hal::sys::EspError;
use esp_idf_hal::temp_sensor::TempSensor;
use esp_idf_hal::units::*;
#[cfg(not(feature = "one-board"))]
use esp_idf_hal::{
    gpio::IOPin,
    sys::{esp, gpio_reset_pin},
};
use std::sync::Arc;
use std::time::{Duration, Instant};
use terralib::board_v2::{fan_pwm_duty, BoardV2, Inputs, Outputs, SAMPLE_INTERVAL};
use terralib::config::{LED_COUNT, MIST_FREQUENCY_DEFAULT_HZ};
use terralib::terrarium::Terrarium;
use terralib::types::{HardwareStatus, SensorValues};

// The LED driver (TPS54201) needs at least 10 kHz.
const LED_PWM_HZ: u32 = 30_000;
// From Intel's 4-pin fan spec.
const FAN_PWM_HZ: u32 = 25_000;

// Longest glitch filter that the hardware has: 1023 cycles at 80 MHz (13 us).
const TACH_FILTER_CYCLES: u16 = 1023;

const ADC_SAMPLES: u32 = 8;

const PD_ADDRESS: u8 = 0x08;
const PD_STATUS0_REGISTER: u8 = 0x00;
const PD_TIMEOUT: TickType = TickType::new_millis(100);

// One-board terrariums have a driver for each LED. Otherwise they share one.
const LED_DRIVERS: usize = if cfg!(feature = "one-board") {
    LED_COUNT
} else {
    1
};

#[cfg(feature = "one-board")]
type FanPwm<'a> = McpwmOutput;
#[cfg(not(feature = "one-board"))]
type FanPwm<'a> = LedcDriver<'a>;

// See the table in pcb/v2/README.md.
pub struct Pins {
    pub vin_sense: gpio::Gpio0,
    pub led_temp: gpio::Gpio1,
    pub disc_vpk: gpio::Gpio2,
    pub disc_i: gpio::Gpio3,
    // One-board terrariums have the PD chip on the same bus as the sensors.
    #[cfg(not(feature = "one-board"))]
    pub pd_sda: gpio::Gpio4,
    #[cfg(not(feature = "one-board"))]
    pub pd_scl: gpio::Gpio5,
    pub water: gpio::Gpio6,
    pub hv_en: gpio::Gpio7,
    pub disc_pwm: gpio::Gpio10,
    pub led_pwm: [AnyOutputPin; LED_DRIVERS],
    pub fan_en: gpio::Gpio18,
    pub fan_pwm: gpio::Gpio19,
    pub fan_tach: gpio::Gpio20,
    pub sda: gpio::Gpio22,
    pub scl: gpio::Gpio23,
}

struct AdcInput<'a, T: ADCPin<Adc = ADC1>>(AdcChannelDriver<'a, T, Arc<AdcDriver<'a, ADC1>>>);

impl<'a, T: ADCPin<Adc = ADC1>> AdcInput<'a, T> {
    fn new(adc: &Arc<AdcDriver<'a, ADC1>>, pin: T) -> Result<Self, EspError> {
        let config = AdcChannelConfig {
            attenuation: attenuation::DB_12,
            calibration: Calibration::Curve,
            ..Default::default()
        };
        Ok(Self(AdcChannelDriver::new(adc.clone(), pin, &config)?))
    }

    // Average voltage in mV. Returns 0 on failure, see terralib::board_v2::Inputs.
    fn read_mv(&mut self) -> u16 {
        let mut sum = 0;
        for _ in 0..ADC_SAMPLES {
            match self.0.read() {
                Ok(mv) => sum += mv as u32,
                Err(err) => {
                    log::error!("Error reading adc: {err}");
                    return 0;
                }
            }
        }
        (sum / ADC_SAMPLES) as u16
    }
}

pub struct RealTerrarium<'a> {
    board: BoardV2,
    // The light and fan settings that were last applied.
    outputs: Outputs,
    last_sample: Option<Instant>,

    vin_sense: AdcInput<'a, gpio::Gpio0>,
    led_temp: AdcInput<'a, gpio::Gpio1>,
    disc_vpk: AdcInput<'a, gpio::Gpio2>,
    disc_i: AdcInput<'a, gpio::Gpio3>,
    water: PinDriver<'a, gpio::Gpio6, gpio::Input>,
    fan_tach: PcntDriver<'a>,
    sensors: Sensors<'a>,

    hv_en: PinDriver<'a, gpio::Gpio7, gpio::Output>,
    mist: MistDriver<'a>,
    led_pwm: [LedcDriver<'a>; LED_DRIVERS],
    fan_en: PinDriver<'a, gpio::Gpio18, gpio::Output>,
    fan_pwm: FanPwm<'a>,
}

impl<'a> RealTerrarium<'a> {
    pub fn new(
        ledc: LEDC,
        adc: ADC1,
        pcnt: PCNT0,
        mut i2c: I2C0,
        temp_sensor: TempSensor,
        mut pins: Pins,
    ) -> anyhow::Result<RealTerrarium<'a>, EspError> {
        // Everything stays off until update() has checked the supply voltage.
        let mut hv_en = PinDriver::output(pins.hv_en)?;
        hv_en.set_low()?;
        let mut fan_en = PinDriver::output(pins.fan_en)?;
        fan_en.set_low()?;

        let mist = MistDriver::new(
            ledc.timer0,
            ledc.channel0,
            pins.disc_pwm,
            MIST_FREQUENCY_DEFAULT_HZ,
        )?;

        // More bits make dimming smoother. 10 is the most that works, since all of
        // the ledc timers share a 40 MHz clock.
        let led_timer = LedcTimerDriver::new(
            ledc.timer1,
            &TimerConfig::new()
                .frequency(Hertz(LED_PWM_HZ))
                .resolution(Resolution::Bits10),
        )?;
        #[cfg(not(feature = "one-board"))]
        let (led_pwm, fan_pwm) = {
            let [led] = pins.led_pwm;
            let fan_timer = LedcTimerDriver::new(
                ledc.timer2,
                &TimerConfig::new().frequency(Hertz(FAN_PWM_HZ)),
            )?;
            (
                [LedcDriver::new(ledc.channel1, led_timer, led)?],
                LedcDriver::new(ledc.channel2, fan_timer, pins.fan_pwm)?,
            )
        };
        #[cfg(feature = "one-board")]
        let (led_pwm, fan_pwm) = {
            let [led1, led2, led3, led4, led5] = pins.led_pwm;
            (
                [
                    LedcDriver::new(ledc.channel1, &led_timer, led1)?,
                    LedcDriver::new(ledc.channel2, &led_timer, led2)?,
                    LedcDriver::new(ledc.channel3, &led_timer, led3)?,
                    LedcDriver::new(ledc.channel4, &led_timer, led4)?,
                    LedcDriver::new(ledc.channel5, &led_timer, led5)?,
                ],
                McpwmOutput::new(pins.fan_pwm.downgrade_output(), FAN_PWM_HZ)?,
            )
        };

        let mut fan_tach = PcntDriver::new(
            pcnt,
            Some(pins.fan_tach),
            None::<gpio::AnyInputPin>,
            None::<gpio::AnyInputPin>,
            None::<gpio::AnyInputPin>,
        )?;
        fan_tach.channel_config(
            PcntChannel::Channel0,
            PinIndex::Pin0,
            PinIndex::Pin1,
            &PcntChannelConfig {
                lctrl_mode: PcntControlMode::Keep,
                hctrl_mode: PcntControlMode::Keep,
                pos_mode: PcntCountMode::Increment,
                neg_mode: PcntCountMode::Hold,
                counter_h_lim: i16::MAX,
                counter_l_lim: i16::MIN,
            },
        )?;
        fan_tach.set_filter_value(TACH_FILTER_CYCLES)?;
        fan_tach.filter_enable()?;
        fan_tach.counter_pause()?;
        fan_tach.counter_clear()?;
        fan_tach.counter_resume()?;

        // Has an external pullup.
        let water = PinDriver::input(pins.water)?;

        let adc = Arc::new(AdcDriver::new(adc)?);
        let vin_sense = AdcInput::new(&adc, pins.vin_sense)?;
        let led_temp = AdcInput::new(&adc, pins.led_temp)?;
        let disc_vpk = AdcInput::new(&adc, pins.disc_vpk)?;
        let disc_i = AdcInput::new(&adc, pins.disc_i)?;

        // The esp32-c6 has one i2c controller that works on these pins, so read
        // the PD chip once, then use the controller for the sensors.
        #[cfg(feature = "one-board")]
        let pd_result = log_pd_contract(&mut i2c, &mut pins.sda, &mut pins.scl);
        #[cfg(not(feature = "one-board"))]
        let pd_result = log_pd_contract(&mut i2c, &mut pins.pd_sda, &mut pins.pd_scl);
        if let Err(err) = pd_result {
            log::warn!("Error reading USB PD chip: {err}");
        }
        // Disconnect the PD pins from the i2c controller.
        #[cfg(not(feature = "one-board"))]
        for pin in [pins.pd_sda.downgrade(), pins.pd_scl.downgrade()] {
            esp!(unsafe { gpio_reset_pin(gpio::Pin::pin(&pin)) })?;
        }
        let sensors = Sensors::new(i2c, pins.sda, pins.scl, temp_sensor)?;

        let now = Instant::now();
        let mut board = if cfg!(feature = "one-board") {
            BoardV2::new_one_board(now)
        } else {
            BoardV2::new(now)
        };
        let outputs = board.outputs(now);
        Ok(Self {
            board,
            outputs,
            last_sample: None,
            vin_sense,
            led_temp,
            disc_vpk,
            disc_i,
            water,
            fan_tach,
            sensors,
            hv_en,
            mist,
            led_pwm,
            fan_en,
            fan_pwm,
        })
    }

    fn read_inputs(&mut self) -> Inputs {
        Inputs {
            vin_sense_mv: self.vin_sense.read_mv(),
            led_temp_mv: self.led_temp.read_mv(),
            disc_vpk_mv: self.disc_vpk.read_mv(),
            disc_i_mv: self.disc_i.read_mv(),
            // R46 and C42 filter out the mister's 108 kHz, so this is ok to read
            // while it runs.
            water_pin_high: self.water.is_high(),
            tach_pulses: self.read_tach_pulses().unwrap_or_else(|err| {
                log::error!("Error reading fan tach: {err}");
                0
            }),
        }
    }

    fn read_tach_pulses(&mut self) -> Result<u32, EspError> {
        let pulses = self.fan_tach.get_counter_value()?;
        self.fan_tach.counter_clear()?;
        Ok(pulses.max(0) as u32)
    }

    fn apply_outputs(&mut self) {
        let new = self.board.outputs(Instant::now());

        // Each output is set even if another one fails.
        // TODO: consider changing the Terrarium trait to return errors
        if let Err(err) = self.hv_en.set_level(new.hv_en.into()) {
            log::error!("Error turning 21.5 V supply on/off: {err}");
        }
        // Set the frequency first so that the mister never starts at the wrong one.
        if new.mist_frequency_hz != self.mist.frequency_hz() {
            if let Err(err) = self.mist.set_frequency(new.mist_frequency_hz) {
                log::error!("Error setting mister frequency: {err}");
            }
        }
        // Does nothing if the mister is already in the right state.
        if let Err(err) = self.mist.set_on(new.mist) {
            log::error!("Error turning mister on/off: {err}");
        }
        if new.leds != self.outputs.leds {
            match self.set_leds(&new.leds) {
                Ok(()) => (self.outputs.light, self.outputs.leds) = (new.light, new.leds),
                Err(err) => log::error!("Error setting led duty cycle: {err}"),
            }
        }
        if new.fan != self.outputs.fan {
            match self.set_fan(new.fan) {
                Ok(()) => self.outputs.fan = new.fan,
                Err(err) => log::error!("Error setting fan: {err}"),
            }
        }
    }

    fn set_leds(&mut self, leds: &[f32; LED_COUNT]) -> Result<(), EspError> {
        // If the LEDs share a driver, they all have the same brightness.
        self.led_pwm
            .iter_mut()
            .zip(leds)
            .try_for_each(|(pwm, led)| set_duty(pwm, *led))
    }

    fn set_fan(&mut self, fan: Option<f32>) -> Result<(), EspError> {
        let duty = fan_pwm_duty(fan);
        #[cfg(feature = "one-board")]
        self.fan_pwm.set_duty(duty)?;
        #[cfg(not(feature = "one-board"))]
        set_duty(&mut self.fan_pwm, duty)?;
        self.fan_en.set_level(fan.is_some().into())
    }
}

// @duty is from 0 to 1.
fn set_duty(channel: &mut LedcDriver, duty: f32) -> Result<(), EspError> {
    let max = channel.get_max_duty() as f32;
    channel.set_duty((duty * max).round() as u32)
}

// Logs what the USB supply agreed to. Only informational, since VIN_SENSE decides
// whether to turn on the power.
fn log_pd_contract(
    i2c: &mut I2C0,
    sda: impl Peripheral<P = impl InputPin + OutputPin>,
    scl: impl Peripheral<P = impl InputPin + OutputPin>,
) -> Result<(), EspError> {
    let config = I2cConfig::new().baudrate(100.kHz().into());
    let mut i2c = I2cDriver::new(i2c, sda, scl, &config)?;
    let mut status = [0; 1];
    i2c.write_read(
        PD_ADDRESS,
        &[PD_STATUS0_REGISTER],
        &mut status,
        PD_TIMEOUT.ticks(),
    )?;
    match terralib::board_v2::pd_contract(status[0]) {
        Some((volts, amps)) => log::info!("USB PD contract: {volts} V, {amps} A"),
        None => log::info!("No USB PD contract (status {:#04x})", status[0]),
    }
    Ok(())
}

impl<'a> Terrarium for RealTerrarium<'a> {
    fn set_lights(&mut self, val: f32) {
        self.set_lights_with_fade(val, 0);
    }

    // The fade happens in update().
    fn set_lights_with_fade(&mut self, val: f32, fade_ms: i32) {
        let fade = Duration::from_millis(fade_ms.max(0) as u64);
        self.board.request_light(val, fade, Instant::now());
        self.apply_outputs();
    }

    fn get_lights(&self) -> f32 {
        self.board.requested_light()
    }

    fn set_light_levels(&mut self, levels: [f32; LED_COUNT]) {
        if cfg!(feature = "one-board") {
            self.board.set_light_levels(levels);
        }
    }

    fn set_mist(&mut self, on: bool) {
        self.board.request_mist(on);
        self.apply_outputs();
    }

    fn get_mist(&self) -> bool {
        self.mist.is_on()
    }

    fn set_mist_frequency(&mut self, hz: u32) {
        self.board.set_mist_frequency(hz);
        self.apply_outputs();
    }

    fn get_mist_frequency(&self) -> u32 {
        self.board.mist_frequency_hz()
    }

    fn set_fans(&mut self, on: bool) {
        self.board.request_fan(on);
        self.apply_outputs();
    }

    fn get_fans(&self) -> bool {
        self.fan_en.is_set_high()
    }

    fn set_fan_speed(&mut self, speed: f32) {
        self.board.set_fan_speed(speed);
    }

    fn update(&mut self) {
        let now = Instant::now();
        if self
            .last_sample
            .is_none_or(|last| now - last >= SAMPLE_INTERVAL)
        {
            let inputs = self.read_inputs();
            self.board.sample(&inputs, now);
            self.last_sample = Some(now);
        }
        self.apply_outputs();
    }

    fn hardware_status(&self) -> Option<HardwareStatus> {
        Some(HardwareStatus {
            separate_leds: cfg!(feature = "one-board"),
            ..self.board.status(&self.outputs)
        })
    }

    fn read_sensors(&mut self) -> Option<SensorValues> {
        self.sensors.read_sensors()
    }

    fn read_cpu_temp(&mut self) -> Option<f32> {
        self.sensors.read_cpu_temp()
    }
}
