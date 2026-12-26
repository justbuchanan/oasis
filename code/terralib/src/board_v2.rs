//! Decision logic for the version 2 boards: power gating, LED derating, mister
//! fault checks, water level, and fan speed. It has no hardware access, so that
//! it can be tested on the host. Resistor values are from pcb/v2/mainboard.

use crate::config::{
    LED_COUNT, MIST_FREQUENCY_DEFAULT_HZ, MIST_FREQUENCY_MAX_HZ, MIST_FREQUENCY_MIN_HZ,
    clamp_mist_frequency_hz,
};
use crate::types::{HardwareStatus, MistFault, MistSweep, SweepPoint};
use std::time::{Duration, Instant};

// How often to call BoardV2::sample().
pub const SAMPLE_INTERVAL: Duration = Duration::from_millis(20);

// VIN_SENSE divider: R4 = 100k, R5 = 15k.
const VIN_VOLTS_PER_MV: f32 = (100.0 + 15.0) / 15.0 / 1000.0;

// USB PD supplies 9 V or more. 9 V - 5% - 0.75 V of cable drop is 7.8 V, and 5 V
// ports are at most 5.5 V.
const VIN_ON_VOLTS: f32 = 7.5;
// Above the 6.2 V where the 21.5 V supply stops (U4, R11, R12).
const VIN_OFF_VOLTS: f32 = 6.8;
// How long VIN has to be good first. Longer after a drop, so that a supply that
// can't carry the load doesn't make the lights blink.
const POWER_ON_DELAY: Duration = Duration::from_millis(500);
const POWER_RETRY_DELAY: Duration = Duration::from_secs(10);
// Time for the 21.5 V supply to start (~10 ms, from C15) before adding loads.
const POWER_SETTLE: Duration = Duration::from_millis(100);
// PD negotiation is done by then.
const POWER_WARN_DELAY: Duration = Duration::from_secs(2);

// LED_TEMP is a 10k B3380 thermistor (TH1) to ground with a 10k pullup (R20).
const NTC_SUPPLY_MV: f32 = 3270.0; // U3, set by R6 and R7
const NTC_PULLUP_OHMS: f32 = 10_000.0;
const NTC_R25_OHMS: f32 = 10_000.0;
const NTC_BETA: f32 = 3380.0;
const KELVIN: f32 = 273.15;
// Colder than -25 C or hotter than 150 C, so not a real temperature.
const NTC_OPEN_MV: u16 = 3000;
const NTC_SHORT_MV: u16 = 100;
const NTC_FAULT_DELAY: Duration = Duration::from_secs(1);
const NTC_RECOVER_DELAY: Duration = Duration::from_secs(5);

// The lid is PETG, which softens near 80 C. The reading can be off by about 3 C.
const LED_FULL_TEMP: f32 = 55.0;
const LED_OFF_TEMP: f32 = 70.0;
// Brightness cap when the temperature is unknown.
const LED_SENSOR_FAULT_CAP: f32 = 0.3;
const LED_TEMP_FILTER: Duration = Duration::from_secs(5);
// The LEDs have to cool by this much before they get brighter.
const LED_TEMP_HYSTERESIS: f32 = 1.0;

// One-board terrariums have a thermistor next to LED1, which can read 20 C lower than
// the hottest LED. These estimate how much hotter than the thermistor each LED gets,
// in C. They're from a thermal model with poor airflow, not measured.
const LED_RISE_BASE: [f32; LED_COUNT] = [0.2, -4.0, -5.3, -4.9, -1.5];
// LED_RISE[j][i] is what LED j adds to LED i at full brightness.
const LED_RISE: [[f32; LED_COUNT]; LED_COUNT] = [
    [2.2, -9.1, -10.6, -10.4, -7.9],
    [0.0, 12.0, 2.0, 0.9, -1.0],
    [0.0, 1.8, 16.6, 3.6, 0.3],
    [0.0, 0.0, 2.6, 18.3, 3.1],
    [0.0, -1.5, -1.2, 2.4, 14.7],
];
// The board takes minutes to heat up. This also keeps the limit from oscillating.
const LED_RISE_FILTER: Duration = Duration::from_secs(120);
// Added to the temperature limits, since they apply to the hottest LED instead of
// the thermistor. With all the LEDs on, this makes about the same limit.
const LED_RISE_MARGIN: f32 = 10.0;

const WATER_DEBOUNCE: Duration = Duration::from_secs(5);

// Mister limits, from pcb/v2/sim/disc_driver.py. Over a 2-4 nF disc at 102-114
// kHz, DISC_VPK is 1.51-2.66 V and DISC_I is at most 0.72 V.
// No disc: 2.80 V or more, set by the lowest breakdown of D9 (122 V).
const DISC_VPK_MAX_MV: u16 = 2750;
// Shorted disc: 1.13 V or less. Drive missing: 0.49 V, the supply rail.
const DISC_VPK_MIN_MV: u16 = 1300;
// 100 mA, the hold current of F3. Shorted disc: 3.28 V until F3 trips.
const DISC_I_MAX_MV: u16 = 2000;
// Covers the 2 ms soft start and the ~2 ms settling time of the peak detector.
const DISC_SETTLE: Duration = Duration::from_millis(50);
// Consecutive bad samples needed to report a fault.
const DISC_FAULT_SAMPLES: u32 = 3;
const DISC_RETRY_DELAY: Duration = Duration::from_secs(60);
// DISC_I is 20 V/A (U7, R34). DISC_VPK divider: R36 + R37 = 2M, R38 = 47k.
const DISC_MA_PER_MV: f32 = 1.0 / 20.0;
const DISC_VOLTS_PER_MV: f32 = (2000.0 + 47.0) / 47.0 / 1000.0;
// 13 points. Each takes one SAMPLE_INTERVAL, for the peak detector to settle.
const SWEEP_STEP_HZ: u32 = 1_000;

// Slowest speed for a Noctua NF-A4x10 24V PWM, about 1050 rpm.
pub const FAN_MIN_SPEED: f32 = 0.2;
const TACH_PULSES_PER_REV: f32 = 2.0;
const TACH_WINDOW: Duration = Duration::from_secs(2);
const FAN_SPINUP: Duration = Duration::from_secs(3);
const FAN_STALL_RPM: f32 = 200.0;

fn vin_volts(mv: u16) -> f32 {
    mv as f32 * VIN_VOLTS_PER_MV
}

// Decides when the 21.5 V supply, which powers the lights, fan, and mister, can
// be on.
#[derive(Default)]
struct PowerGate {
    on_since: Option<Instant>,
    good_since: Option<Instant>,
    bad_since: Option<Instant>,
    dropped: bool,
    warned: bool,
}

impl PowerGate {
    fn update(&mut self, vin: f32, now: Instant) {
        if self.on_since.is_some() {
            if vin < VIN_OFF_VOLTS {
                log::warn!("USB supply dropped to {vin:.1} V, turning off lights, fan, and mister");
                *self = Self {
                    dropped: true,
                    warned: true,
                    ..Self::default()
                };
            }
            return;
        }

        if vin < VIN_ON_VOLTS {
            self.good_since = None;
            let bad_since = *self.bad_since.get_or_insert(now);
            if !self.warned && now - bad_since >= POWER_WARN_DELAY {
                self.warned = true;
                log::warn!(
                    "USB supply is only {vin:.1} V, lights, fan, and mister stay off. They need USB PD with 9 V or more."
                );
            }
            return;
        }

        self.bad_since = None;
        let good_since = *self.good_since.get_or_insert(now);
        let delay = if self.dropped {
            POWER_RETRY_DELAY
        } else {
            POWER_ON_DELAY
        };
        if now - good_since >= delay {
            log::info!("USB supply is {vin:.1} V, turning on the 21.5 V supply");
            self.on_since = Some(now);
        }
    }

    fn is_on(&self) -> bool {
        self.on_since.is_some()
    }

    fn loads_allowed(&self, now: Instant) -> bool {
        self.on_since.is_some_and(|t| now - t >= POWER_SETTLE)
    }
}

// Returns None if the thermistor is open or shorted.
fn thermistor_temp(mv: u16) -> Option<f32> {
    if !(NTC_SHORT_MV..=NTC_OPEN_MV).contains(&mv) {
        return None;
    }
    let mv = mv as f32;
    let ohms = NTC_PULLUP_OHMS * mv / (NTC_SUPPLY_MV - mv);
    let inv_kelvin = 1.0 / (25.0 + KELVIN) + (ohms / NTC_R25_OHMS).ln() / NTC_BETA;
    Some(1.0 / inv_kelvin - KELVIN)
}

// Fraction of the requested brightness to use at an LED board temperature.
fn led_derating(temp: f32) -> f32 {
    ((LED_OFF_TEMP - temp) / (LED_OFF_TEMP - LED_FULL_TEMP)).clamp(0.0, 1.0)
}

// How much hotter than the thermistor the hottest LED gets, if the LEDs stay on at
// these brightnesses.
fn hottest_led_rise(leds: &[f32; LED_COUNT]) -> f32 {
    (0..LED_COUNT)
        .map(|i| {
            let added: f32 = leds
                .iter()
                .zip(&LED_RISE)
                .map(|(led, row)| led * row[i])
                .sum();
            LED_RISE_BASE[i] + added
        })
        .fold(0.0, f32::max)
}

// Limits the brightness based on the LED board's thermistor.
#[derive(Default)]
struct LedThermal {
    // Estimated difference between the hottest LED and the thermistor, smoothed. None
    // if the thermistor's temperature is used as is.
    rise: Option<f32>,
    // Smoothed. None before the first reading and when the sensor is broken.
    temp: Option<f32>,
    // Follows temp up right away, but down only after LED_TEMP_HYSTERESIS.
    derating_temp: f32,
    last_update: Option<Instant>,
    good_since: Option<Instant>,
    bad_since: Option<Instant>,
    fault: bool,
}

impl LedThermal {
    // @leds is the brightness of each LED since the last update.
    fn update(&mut self, mv: u16, leds: &[f32; LED_COUNT], now: Instant) {
        let Some(reading) = thermistor_temp(mv) else {
            self.good_since = None;
            let bad_since = *self.bad_since.get_or_insert(now);
            if !self.fault && now - bad_since >= NTC_FAULT_DELAY {
                log::error!(
                    "LED temperature sensor is open or shorted ({mv} mV), limiting lights to {:.0}%",
                    LED_SENSOR_FAULT_CAP * 100.0
                );
                self.fault = true;
                self.temp = None;
            }
            return;
        };

        self.bad_since = None;
        let good_since = *self.good_since.get_or_insert(now);
        if self.fault {
            if now - good_since < NTC_RECOVER_DELAY {
                return;
            }
            log::info!("LED temperature sensor works again");
            self.fault = false;
        }

        let temp = match (self.temp, self.last_update) {
            (Some(temp), Some(last)) => {
                let smooth = |from: f32, to: f32, filter: Duration| {
                    let dt = (now - last).as_secs_f32();
                    from + (to - from) * (1.0 - (-dt / filter.as_secs_f32()).exp())
                };
                if let Some(rise) = &mut self.rise {
                    *rise = smooth(*rise, hottest_led_rise(leds), LED_RISE_FILTER);
                }
                smooth(temp, reading, LED_TEMP_FILTER)
            }
            _ => {
                self.derating_temp = reading;
                reading
            }
        };
        self.temp = Some(temp);
        self.last_update = Some(now);
        self.derating_temp = self.derating_temp.clamp(temp, temp + LED_TEMP_HYSTERESIS);
    }

    fn limit(&self) -> f32 {
        match self.temp {
            Some(_) => led_derating(match self.rise {
                Some(rise) => self.derating_temp + rise - LED_RISE_MARGIN,
                None => self.derating_temp,
            }),
            None => LED_SENSOR_FAULT_CAP,
        }
    }

    // Temperature of the hottest LED, or the thermistor if that's not estimated.
    fn hottest(&self) -> Option<f32> {
        self.temp.map(|temp| temp + self.rise.unwrap_or(0.0))
    }

    fn apply(&self, brightness: f32) -> f32 {
        match self.temp {
            Some(_) => brightness * self.limit(),
            None => brightness.min(self.limit()),
        }
    }
}

// Fades are done in software, so that the thermal limit also applies during one.
struct LightFade {
    from: f32,
    to: f32,
    start: Instant,
    duration: Duration,
}

impl LightFade {
    fn value(&self, now: Instant) -> f32 {
        let elapsed = now - self.start;
        if elapsed >= self.duration {
            return self.to;
        }
        let progress = elapsed.as_secs_f32() / self.duration.as_secs_f32();
        self.from + (self.to - self.from) * progress
    }

    fn set(&mut self, to: f32, duration: Duration, now: Instant) {
        *self = Self {
            from: self.value(now),
            to,
            start: now,
            duration,
        };
    }
}

// Debounces the float sensor. The float bobs, so rather than needing a steady
// reading, this changes once the new level has outweighed the old one by
// WATER_DEBOUNCE.
#[derive(Default)]
struct WaterLevel {
    low: bool,
    disagree: Duration,
    last_update: Option<Instant>,
}

impl WaterLevel {
    fn update(&mut self, low: bool, now: Instant) {
        let Some(last) = self.last_update.replace(now) else {
            // Trust the first reading, so that a dry mister doesn't start at boot.
            self.set(low);
            return;
        };
        // A late sample shouldn't count for more than a few on-time ones.
        let dt = (now - last).min(SAMPLE_INTERVAL * 10);
        if low == self.low {
            self.disagree = self.disagree.saturating_sub(dt);
        } else {
            self.disagree += dt;
            if self.disagree >= WATER_DEBOUNCE {
                self.set(low);
            }
        }
    }

    fn set(&mut self, low: bool) {
        if low {
            log::warn!("Water is low, mister stays off");
        } else if self.low {
            log::info!("Water level is ok again");
        }
        self.low = low;
        self.disagree = Duration::ZERO;
    }
}

// Decodes PD_STATUS0 of the HUSB238 into volts and amps. Returns None if there is
// no USB PD contract.
pub fn pd_contract(status0: u8) -> Option<(u8, f32)> {
    const AMPS: [f32; 16] = [
        0.5, 0.7, 1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5, 2.75, 3.0, 3.25, 3.5, 4.0, 4.5, 5.0,
    ];
    let volts = match status0 >> 4 {
        1 => 5,
        2 => 9,
        3 => 12,
        4 => 15,
        5 => 18,
        6 => 20,
        _ => return None,
    };
    Some((volts, AMPS[(status0 & 0xf) as usize]))
}

fn check_disc(vpk_mv: u16, i_mv: u16) -> Option<MistFault> {
    if i_mv > DISC_I_MAX_MV {
        Some(MistFault::HighCurrent)
    } else if vpk_mv > DISC_VPK_MAX_MV {
        Some(MistFault::HighVoltage)
    } else if vpk_mv < DISC_VPK_MIN_MV {
        Some(MistFault::LowVoltage)
    } else {
        None
    }
}

// Steps through the allowed frequencies once per misting, to record how the disc
// responds. Only a measurement: nothing acts on the result.
#[derive(Default)]
enum SweepState {
    // Until the disc has settled and reads normal.
    #[default]
    Waiting,
    // Holds the points measured so far.
    Running(Vec<SweepPoint>),
    Done,
}

fn sweep_hz(index: usize) -> u32 {
    MIST_FREQUENCY_MIN_HZ + index as u32 * SWEEP_STEP_HZ
}

// @points must not be empty.
fn finish_sweep(points: Vec<SweepPoint>) -> MistSweep {
    let peak = points.iter().max_by(|a, b| a.ma.total_cmp(&b.ma)).unwrap();
    let (peak_hz, peak_ma) = (peak.hz, peak.ma);
    let list: Vec<String> = points
        .iter()
        .map(|p| format!("{}:{:.1}:{:.0}", p.hz / 1000, p.ma, p.vpk))
        .collect();
    log::info!(
        "Mister sweep: peak {peak_ma:.1} mA at {} kHz, kHz:mA:V {}",
        peak_hz / 1000,
        list.join(" ")
    );
    MistSweep {
        peak_hz,
        peak_ma,
        points,
    }
}

// Decides whether the mister runs, and turns it off on a fault. After a fault, it
// stays off until it's requested again or DISC_RETRY_DELAY passes.
#[derive(Default)]
struct MistGuard {
    requested: bool,
    running_since: Option<Instant>,
    bad_samples: u32,
    latched_at: Option<Instant>,
    // The latest fault. Cleared once the disc reads normal.
    fault: Option<MistFault>,
    sweep: SweepState,
    // From the latest misting, once its sweep is done.
    last_sweep: Option<MistSweep>,
}

impl MistGuard {
    fn request(&mut self, on: bool) {
        self.requested = on;
        if !on {
            self.latched_at = None;
        }
    }

    // Starts or stops the mister. @allowed is false without power or water.
    fn update(&mut self, allowed: bool, now: Instant) {
        if self.latched_at.is_some_and(|t| now - t >= DISC_RETRY_DELAY) {
            self.latched_at = None;
        }
        if !(allowed && self.requested && self.latched_at.is_none()) {
            self.running_since = None;
            self.bad_samples = 0;
            self.sweep = SweepState::Waiting;
        } else if self.running_since.is_none() {
            self.running_since = Some(now);
            self.last_sweep = None;
        }
    }

    // The frequency to measure during a sweep, otherwise None.
    fn sweep_frequency_hz(&self) -> Option<u32> {
        match &self.sweep {
            SweepState::Running(points) => Some(sweep_hz(points.len())),
            _ => None,
        }
    }

    // Records a reading at sweep_frequency_hz(), then goes to the next one.
    fn advance_sweep(&mut self, vpk_mv: u16, i_mv: u16) {
        match &mut self.sweep {
            SweepState::Waiting => self.sweep = SweepState::Running(Vec::new()),
            SweepState::Running(points) => {
                points.push(SweepPoint {
                    hz: sweep_hz(points.len()),
                    ma: i_mv as f32 * DISC_MA_PER_MV,
                    vpk: vpk_mv as f32 * DISC_VOLTS_PER_MV,
                });
                if sweep_hz(points.len()) > MIST_FREQUENCY_MAX_HZ {
                    self.last_sweep = Some(finish_sweep(std::mem::take(points)));
                    self.sweep = SweepState::Done;
                }
            }
            SweepState::Done => {}
        }
    }

    // Checks readings that were taken at @now.
    fn check(&mut self, vpk_mv: u16, i_mv: u16, now: Instant) {
        if !self.running_since.is_some_and(|t| now - t >= DISC_SETTLE) {
            return;
        }
        let Some(fault) = check_disc(vpk_mv, i_mv) else {
            self.bad_samples = 0;
            self.fault = None;
            self.advance_sweep(vpk_mv, i_mv);
            return;
        };
        // Go back to the configured frequency, so that a disc that only reads bad
        // at another one keeps working.
        if let Some(hz) = self.sweep_frequency_hz() {
            log::warn!(
                "Mister sweep stopped at {hz} Hz: {fault:?} (DISC_VPK {vpk_mv} mV, DISC_I {i_mv} mV)"
            );
            self.sweep = SweepState::Done;
        }
        self.bad_samples += 1;
        if self.bad_samples >= DISC_FAULT_SAMPLES {
            log::error!(
                "Mister fault, turning it off: {fault:?} (DISC_VPK {vpk_mv} mV, DISC_I {i_mv} mV)"
            );
            self.fault = Some(fault);
            self.latched_at = Some(now);
        }
    }
}

// Measures the fan speed and logs when it stalls.
#[derive(Default)]
struct FanTach {
    on_since: Option<Instant>,
    window_start: Option<Instant>,
    pulses: u32,
    // None if the fan is off or hasn't been measured yet.
    rpm: Option<f32>,
    stalled: bool,
}

impl FanTach {
    fn update(&mut self, on: bool, pulses: u32, now: Instant) {
        if !on {
            *self = Self::default();
            return;
        }
        let on_since = *self.on_since.get_or_insert(now);
        if now - on_since < FAN_SPINUP {
            return;
        }
        let Some(start) = self.window_start else {
            self.window_start = Some(now);
            return;
        };
        self.pulses += pulses;
        let elapsed = now - start;
        if elapsed < TACH_WINDOW {
            return;
        }

        let rpm = self.pulses as f32 / TACH_PULSES_PER_REV / elapsed.as_secs_f32() * 60.0;
        let stalled = rpm < FAN_STALL_RPM;
        if stalled && !self.stalled {
            log::warn!("Fan reads {rpm:.0} rpm. It's stalled, unplugged, or has no tach wire.");
        } else if self.stalled && !stalled {
            log::info!("Fan is turning again, {rpm:.0} rpm");
        }
        self.stalled = stalled;
        self.rpm = Some(rpm);
        self.window_start = Some(now);
        self.pulses = 0;
    }
}

// One round of readings. A failed ADC read should be passed as 0, which turns
// everything off or down.
#[derive(Clone, Copy, Debug)]
pub struct Inputs {
    pub vin_sense_mv: u16,
    pub led_temp_mv: u16,
    pub disc_vpk_mv: u16,
    pub disc_i_mv: u16,
    // The float sensor pulls this low when the tank is low. High if unplugged.
    pub water_pin_high: bool,
    // Tach pulses since the last sample.
    pub tach_pulses: u32,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Outputs {
    pub hv_en: bool,
    // LED drive, from 0 to 1.
    pub light: f32,
    // The same, for each LED. Only for boards that can set them separately.
    pub leds: [f32; LED_COUNT],
    // None if the fan is off, otherwise FAN_MIN_SPEED to 1.
    pub fan: Option<f32>,
    pub mist: bool,
    pub mist_frequency_hz: u32,
}

// Fraction of the time that FAN_PWM is high. Q5 inverts it, so high is slow. It
// idles low when the fan is off.
pub fn fan_pwm_duty(fan: Option<f32>) -> f32 {
    fan.map_or(0.0, |speed| 1.0 - speed)
}

// Turns requests (from the schedule, overrides, and effects) and sensor readings
// into what the hardware should do.
pub struct BoardV2 {
    vin: f32,
    power: PowerGate,
    light: LightFade,
    light_levels: [f32; LED_COUNT],
    // From the latest outputs()
    leds: [f32; LED_COUNT],
    led_thermal: LedThermal,
    water: WaterLevel,
    mist: MistGuard,
    mist_frequency_hz: u32,
    fan_on: bool,
    fan_speed: f32,
    tach: FanTach,
}

impl BoardV2 {
    pub fn new(now: Instant) -> Self {
        Self {
            vin: 0.0,
            power: PowerGate::default(),
            light: LightFade {
                from: 0.0,
                to: 0.0,
                start: now,
                duration: Duration::ZERO,
            },
            light_levels: [1.0; LED_COUNT],
            leds: [0.0; LED_COUNT],
            led_thermal: LedThermal::default(),
            water: WaterLevel::default(),
            mist: MistGuard::default(),
            mist_frequency_hz: MIST_FREQUENCY_DEFAULT_HZ,
            fan_on: false,
            fan_speed: 1.0,
            tach: FanTach::default(),
        }
    }

    // For a board that has the LEDs on it, with a driver for each.
    pub fn new_one_board(now: Instant) -> Self {
        let mut board = Self::new(now);
        board.led_thermal.rise = Some(0.0);
        board
    }

    pub fn request_light(&mut self, brightness: f32, fade: Duration, now: Instant) {
        self.light.set(brightness, fade, now);
    }

    // The brightness that was asked for, before any limits.
    pub fn requested_light(&self) -> f32 {
        self.light.to
    }

    pub fn set_light_levels(&mut self, levels: [f32; LED_COUNT]) {
        self.light_levels = levels;
    }

    pub fn request_mist(&mut self, on: bool) {
        self.mist.request(on);
    }

    pub fn set_mist_frequency(&mut self, hz: u32) {
        self.mist_frequency_hz = clamp_mist_frequency_hz(hz);
    }

    // The configured frequency, even during a sweep.
    pub fn mist_frequency_hz(&self) -> u32 {
        self.mist_frequency_hz
    }

    pub fn request_fan(&mut self, on: bool) {
        self.fan_on = on;
    }

    pub fn set_fan_speed(&mut self, speed: f32) {
        self.fan_speed = speed;
    }

    // The latest outputs() must have been applied since the previous sample.
    pub fn sample(&mut self, inputs: &Inputs, now: Instant) {
        self.vin = vin_volts(inputs.vin_sense_mv);
        self.power.update(self.vin, now);
        self.led_thermal.update(inputs.led_temp_mv, &self.leds, now);
        self.water.update(!inputs.water_pin_high, now);
        self.mist.check(inputs.disc_vpk_mv, inputs.disc_i_mv, now);
        let fan_on = self.outputs(now).fan.is_some();
        self.tach.update(fan_on, inputs.tach_pulses, now);
    }

    pub fn outputs(&mut self, now: Instant) -> Outputs {
        let powered = self.power.loads_allowed(now);
        self.mist.update(powered && !self.water.low, now);
        let light = if powered {
            self.led_thermal.apply(self.light.value(now))
        } else {
            0.0
        };
        self.leds = self.light_levels.map(|level| level * light);
        Outputs {
            hv_en: self.power.is_on(),
            light,
            leds: self.leds,
            fan: (powered && self.fan_on).then_some(self.fan_speed.clamp(FAN_MIN_SPEED, 1.0)),
            mist: self.mist.running_since.is_some(),
            mist_frequency_hz: self
                .mist
                .sweep_frequency_hz()
                .unwrap_or(self.mist_frequency_hz),
        }
    }

    pub fn status(&self, outputs: &Outputs) -> HardwareStatus {
        HardwareStatus {
            vin: self.vin,
            power_ok: self.power.is_on(),
            light_output: outputs.light,
            separate_leds: false, // the caller sets this
            light_limit: self.led_thermal.limit(),
            led_temp: self.led_thermal.hottest(),
            fan_rpm: self.tach.rpm,
            water_low: self.water.low,
            mist_fault: self.mist.fault,
            mist_sweep: self.mist.last_sweep.clone(),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const VIN_15V: u16 = 1957;
    const VIN_9V: u16 = 1174;
    const VIN_5V: u16 = 652;

    // Readings of a working board while the mister runs.
    const NORMAL: Inputs = Inputs {
        vin_sense_mv: VIN_15V,
        led_temp_mv: 1635, // 25 C
        disc_vpk_mv: 1940,
        disc_i_mv: 630,
        water_pin_high: true,
        tach_pulses: 3, // 4500 rpm
    };

    struct Sim {
        board: BoardV2,
        now: Instant,
        inputs: Inputs,
    }

    impl Sim {
        fn new() -> Self {
            let now = Instant::now();
            Self {
                board: BoardV2::new(now),
                now,
                inputs: NORMAL,
            }
        }

        // A board that's powered, with everything requested on.
        fn running() -> Self {
            let mut sim = Self::new();
            sim.board.request_light(0.8, Duration::ZERO, sim.now);
            sim.board.request_mist(true);
            sim.board.request_fan(true);
            sim.run(1.0);
            sim
        }

        fn step(&mut self) -> Outputs {
            self.now += SAMPLE_INTERVAL;
            self.board.sample(&self.inputs, self.now);
            self.board.outputs(self.now)
        }

        fn run(&mut self, secs: f32) -> Outputs {
            for _ in 0..(secs / SAMPLE_INTERVAL.as_secs_f32()).round() as u32 {
                self.step();
            }
            self.board.outputs(self.now)
        }

        fn status(&mut self) -> HardwareStatus {
            let outputs = self.board.outputs(self.now);
            self.board.status(&outputs)
        }
    }

    // Inverse of thermistor_temp().
    fn led_temp_mv(temp: f32) -> u16 {
        let ohms =
            NTC_R25_OHMS * (NTC_BETA * (1.0 / (temp + KELVIN) - 1.0 / (25.0 + KELVIN))).exp();
        (NTC_SUPPLY_MV * ohms / (ohms + NTC_PULLUP_OHMS)).round() as u16
    }

    #[track_caller]
    fn assert_near(a: f32, b: f32, tolerance: f32) {
        assert!((a - b).abs() <= tolerance, "{a} is not near {b}");
    }

    #[test]
    fn everything_runs_on_a_good_supply() {
        for vin in [VIN_9V, VIN_15V] {
            let mut sim = Sim::running();
            sim.inputs.vin_sense_mv = vin;
            assert_eq!(
                sim.run(10.0),
                Outputs {
                    hv_en: true,
                    light: 0.8,
                    leds: [0.8; LED_COUNT],
                    fan: Some(1.0),
                    mist: true,
                    mist_frequency_hz: 108_000,
                }
            );
            let status = sim.status();
            assert!(status.power_ok && !status.water_low);
            assert_eq!(status.mist_fault, None);
            assert_near(status.fan_rpm.unwrap(), 4500.0, 50.0);
        }
    }

    #[test]
    fn light_levels_scale_the_light_and_its_limits() {
        let mut sim = Sim::running();
        sim.board.set_light_levels([0.0, 0.25, 0.5, 0.75, 1.0]);
        let leds = sim.run(1.0).leds;
        for (led, expected) in leds.into_iter().zip([0.0, 0.2, 0.4, 0.6, 0.8]) {
            assert_near(led, expected, 0.001);
        }
        // hot LEDs turn everything off
        sim.inputs.led_temp_mv = led_temp_mv(75.0);
        assert_eq!(sim.run(60.0).leds, [0.0; LED_COUNT]);
    }

    #[test]
    fn everything_stays_off_on_a_5v_port() {
        let mut sim = Sim::new();
        sim.inputs.vin_sense_mv = VIN_5V;
        sim.board.request_light(0.8, Duration::ZERO, sim.now);
        sim.board.request_mist(true);
        sim.board.request_fan(true);
        let off = Outputs {
            hv_en: false,
            light: 0.0,
            leds: [0.0; LED_COUNT],
            fan: None,
            mist: false,
            mist_frequency_hz: 108_000,
        };
        for _ in 0..1000 {
            assert_eq!(sim.step(), off);
        }
        let status = sim.status();
        assert!(!status.power_ok);
        assert_near(status.vin, 5.0, 0.05);
        assert_eq!(sim.board.requested_light(), 0.8);
        assert_eq!(status.mist_fault, None);

        // 5.5 V is the most that a 5 V port can supply
        sim.inputs.vin_sense_mv = 718;
        assert_eq!(sim.run(10.0), off);
        // PD finishes late
        sim.inputs.vin_sense_mv = VIN_15V;
        assert!(sim.run(1.0).mist);
    }

    #[test]
    fn supply_starts_before_the_loads() {
        let mut sim = Sim::new();
        sim.board.request_light(1.0, Duration::ZERO, sim.now);
        assert!(!sim.run(0.4).hv_en);
        while !sim.step().hv_en {}
        let hv_on = sim.now;
        while sim.step().light == 0.0 {}
        assert!(sim.now - hv_on >= POWER_SETTLE);
    }

    #[test]
    fn supply_drop_turns_off_and_waits() {
        let mut sim = Sim::running();
        sim.inputs.vin_sense_mv = 860; // 6.6 V
        let out = sim.step();
        assert!(!out.hv_en && !out.mist && out.fan.is_none() && out.light == 0.0);
        sim.inputs.vin_sense_mv = VIN_9V;
        assert!(!sim.run(9.0).hv_en);
        assert!(sim.run(2.0).hv_en);
    }

    #[test]
    fn small_supply_sag_is_ok() {
        let mut sim = Sim::running();
        sim.inputs.vin_sense_mv = 913; // 7.0 V
        assert!(sim.run(10.0).hv_en);
    }

    #[test]
    fn thermistor_temps() {
        // Resistances from the NCP18XH103F03RB datasheet's B25/50.
        for (ohms, temp) in [(10_000.0, 25.0), (4_161.0, 50.0)] {
            let mv = NTC_SUPPLY_MV * ohms / (ohms + NTC_PULLUP_OHMS);
            assert_near(thermistor_temp(mv as u16).unwrap(), temp, 0.2);
        }
        for temp in [-10.0, 0.0, 60.0, 75.0, 100.0] {
            assert_near(thermistor_temp(led_temp_mv(temp)).unwrap(), temp, 0.2);
        }
        // An overheated board must not look like a broken sensor.
        assert!(thermistor_temp(led_temp_mv(140.0)).is_some());
        assert_eq!(thermistor_temp(0), None);
        assert_eq!(thermistor_temp(3270), None);
        assert_eq!(thermistor_temp(u16::MAX), None);
    }

    #[test]
    fn derating_curve() {
        assert_eq!(led_derating(-20.0), 1.0);
        assert_eq!(led_derating(55.0), 1.0);
        assert_near(led_derating(62.5), 0.5, 1e-6);
        assert_eq!(led_derating(70.0), 0.0);
        assert_eq!(led_derating(120.0), 0.0);
    }

    #[test]
    fn hot_leds_dim() {
        let mut sim = Sim::running();
        for (temp, scale) in [(54.0, 1.0), (62.5, 0.5), (71.0, 0.0)] {
            sim.inputs.led_temp_mv = led_temp_mv(temp);
            assert_near(sim.run(60.0).light, 0.8 * scale, 0.02);
        }
        assert_eq!(sim.board.requested_light(), 0.8);
        // A new request is limited right away.
        sim.board.request_light(1.0, Duration::ZERO, sim.now);
        assert_eq!(sim.board.outputs(sim.now).light, 0.0);

        sim.inputs.led_temp_mv = led_temp_mv(40.0);
        assert_eq!(sim.run(60.0).light, 1.0);
    }

    // (levels, thermistor C, hottest LED C) at full brightness in a 35 C room, from the
    // thermal model.
    const ONE_BOARD_CASES: [([f32; LED_COUNT], f32, f32); 4] = [
        ([1.0, 1.0, 1.0, 1.0, 1.0], 69.1, 78.6),
        ([0.0, 1.0, 1.0, 1.0, 1.0], 56.4, 76.3),
        ([0.0, 1.0, 1.0, 1.0, 0.0], 52.6, 70.5),
        ([0.0, 0.0, 0.0, 1.0, 0.0], 46.7, 60.1),
    ];

    #[test]
    fn hottest_led_estimate_matches_the_thermal_model() {
        for (levels, thermistor, hottest) in ONE_BOARD_CASES {
            assert_near(thermistor + hottest_led_rise(&levels), hottest, 0.6);
        }
        // never lower than the thermistor
        assert_near(hottest_led_rise(&[0.0; LED_COUNT]), 0.2, 0.01);
    }

    // The board heats up when the lights are on, and the lights dim when it's hot.
    #[test]
    fn one_board_limit_settles_below_the_softening_temperature() {
        const ROOM: f32 = 35.0;
        for (levels, thermistor, hottest) in ONE_BOARD_CASES {
            let mut sim = Sim::new();
            sim.board = BoardV2::new_one_board(sim.now);
            sim.board.set_light_levels(levels);
            sim.board.request_light(1.0, Duration::ZERO, sim.now);
            let mut temps = [ROOM; 2];
            let mut light = 0.0;
            let mut range = (f32::MAX, 0.0_f32);
            for second in 0..3600 {
                for (temp, full) in temps.iter_mut().zip([thermistor, hottest]) {
                    *temp += (ROOM + (full - ROOM) * light - *temp) / 300.0;
                }
                sim.inputs.led_temp_mv = led_temp_mv(temps[0]);
                light = sim.run(1.0).light;
                assert!(temps[1] < 73.0, "{levels:?}: {temps:?}");
                if second > 3000 {
                    range = (range.0.min(light), range.1.max(light));
                }
            }
            assert!(range.1 - range.0 < 0.03, "{levels:?} oscillates: {range:?}");
            assert_near(sim.status().led_temp.unwrap(), temps[1], 2.0);
            // Cool enough to not need dimming
            assert_eq!(light == 1.0, hottest < 65.0, "{levels:?}: {light}");
        }
    }

    #[test]
    fn hot_leds_dim_during_fade() {
        let mut sim = Sim::running();
        sim.inputs.led_temp_mv = led_temp_mv(62.5);
        sim.run(60.0);
        sim.board
            .request_light(0.0, Duration::from_secs(10), sim.now);
        assert_near(sim.run(5.0).light, 0.4 * 0.5, 0.02);
        assert_eq!(sim.run(5.0).light, 0.0);
    }

    #[test]
    fn brightness_is_steady_with_a_noisy_sensor() {
        let mut sim = Sim::running();
        sim.inputs.led_temp_mv = led_temp_mv(61.0);
        let steady = sim.run(60.0).light;
        for i in 0..5000 {
            // +/- 2 C
            sim.inputs.led_temp_mv = led_temp_mv(61.0 + ((i * 7) % 5) as f32 - 2.0);
            assert_near(sim.step().light, steady, 0.01);
        }
    }

    #[test]
    fn broken_thermistor_caps_brightness() {
        for mv in [0, 3270] {
            let mut sim = Sim::running();
            sim.inputs.led_temp_mv = mv;
            assert_near(sim.run(2.0).light, 0.3, 1e-6);
            assert_eq!(sim.status().led_temp, None);
            // It's a cap, so a dimmer request isn't changed.
            sim.board.request_light(0.2, Duration::ZERO, sim.now);
            assert_eq!(sim.step().light, 0.2);

            sim.board.request_light(0.8, Duration::ZERO, sim.now);
            sim.inputs.led_temp_mv = NORMAL.led_temp_mv;
            assert_near(sim.run(4.0).light, 0.3, 1e-6);
            assert_near(sim.run(2.0).light, 0.8, 1e-6);
        }
    }

    #[test]
    fn thermistor_glitch_is_ignored() {
        let mut sim = Sim::running();
        sim.inputs.led_temp_mv = 0;
        assert_eq!(sim.run(0.5).light, 0.8);
        sim.inputs.led_temp_mv = NORMAL.led_temp_mv;
        assert_eq!(sim.run(2.0).light, 0.8);
    }

    #[test]
    fn thermistor_broken_at_boot() {
        let mut sim = Sim::new();
        sim.inputs.led_temp_mv = 3270;
        sim.board.request_light(1.0, Duration::ZERO, sim.now);
        for _ in 0..500 {
            assert!(sim.step().light <= 0.3);
        }
    }

    #[test]
    fn low_water_stops_mister() {
        let mut sim = Sim::running();
        sim.inputs.water_pin_high = false;
        assert!(sim.run(4.0).mist);
        let out = sim.run(2.0);
        assert!(!out.mist && out.fan.is_some() && out.light > 0.0);
        assert!(sim.status().water_low);
        // refilled
        sim.inputs.water_pin_high = true;
        assert!(!sim.run(4.0).mist);
        assert!(sim.run(2.0).mist);
        assert!(!sim.status().water_low);
    }

    #[test]
    fn low_water_at_boot_never_starts_mister() {
        let mut sim = Sim::new();
        sim.inputs.water_pin_high = false;
        sim.board.request_mist(true);
        for _ in 0..1000 {
            assert!(!sim.step().mist);
        }
    }

    #[test]
    fn bobbing_float() {
        let mut sim = Sim::running();
        // Low 40% of the time is ok, low 80% of the time is low.
        for i in 0..5000 {
            sim.inputs.water_pin_high = i % 50 >= 20;
            assert!(sim.step().mist);
        }
        for i in 0..5000 {
            sim.inputs.water_pin_high = i % 50 >= 40;
            sim.step();
        }
        assert!(sim.status().water_low);
    }

    #[test]
    fn pd_contracts() {
        assert_eq!(pd_contract(0x45), Some((15, 1.75)));
        assert_eq!(pd_contract(0x2a), Some((9, 3.0)));
        assert_eq!(pd_contract(0x00), None);
        assert_eq!(pd_contract(0xff), None);
    }

    #[test]
    fn disc_limits() {
        // From pcb/v2/sim/disc_driver.py, in mV.
        for (vpk, i) in [
            (1943, 630), // normal
            (1954, 277), // dry
            (2658, 165), // 2 nF at 102 kHz
            (2449, 721), // 2 nF at 108 kHz
            (1509, 96),  // 4 nF at 114 kHz
        ] {
            assert_eq!(check_disc(vpk, i), None);
        }
        assert_eq!(check_disc(2800, 1140), Some(MistFault::HighVoltage));
        assert_eq!(check_disc(3098, 1164), Some(MistFault::HighVoltage));
        assert_eq!(check_disc(1132, 3280), Some(MistFault::HighCurrent));
        // shorted, after F3 trips
        assert_eq!(check_disc(133, 1939), Some(MistFault::LowVoltage));
        // drive stuck high or missing
        assert_eq!(check_disc(490, 1), Some(MistFault::LowVoltage));
        // ADC failure
        assert_eq!(check_disc(0, 0), Some(MistFault::LowVoltage));
    }

    #[test]
    fn mist_fault_latches_until_next_request() {
        let mut sim = Sim::running();
        sim.inputs.disc_vpk_mv = 2940;
        assert!(sim.step().mist, "one bad sample isn't a fault");
        assert!(!sim.run(0.1).mist);
        // The disc is off now, so this reads the supply rail.
        sim.inputs.disc_vpk_mv = 490;
        sim.inputs.disc_i_mv = 0;
        // The controller repeats the request constantly.
        for _ in 0..100 {
            sim.board.request_mist(true);
            assert!(!sim.step().mist);
        }
        assert_eq!(sim.status().mist_fault, Some(MistFault::HighVoltage));

        sim.board.request_mist(false);
        sim.step();
        // still reported while it's off
        assert_eq!(sim.status().mist_fault, Some(MistFault::HighVoltage));
        sim.board.request_mist(true);
        sim.inputs = NORMAL;
        assert!(sim.run(1.0).mist);
        assert_eq!(sim.status().mist_fault, None);
    }

    #[test]
    fn mist_fault_retries_after_cooldown() {
        let mut sim = Sim::running();
        sim.inputs.disc_i_mv = 3280;
        assert!(!sim.run(0.1).mist);
        assert!(!sim.run(59.0).mist);
        let mut on_steps = 0;
        for _ in 0..500 {
            on_steps += sim.step().mist as u32;
        }
        assert!((1..=6).contains(&on_steps), "{on_steps}");
    }

    #[test]
    fn mister_startup_readings_are_ignored() {
        let mut sim = Sim::new();
        sim.board.request_mist(true);
        sim.inputs.disc_vpk_mv = 490;
        while !sim.step().mist {}
        assert!(sim.step().mist);
        sim.inputs = NORMAL;
        assert!(sim.run(1.0).mist);
        assert_eq!(sim.status().mist_fault, None);
    }

    // A disc with a resonance at 106 kHz.
    fn resonant_i_mv(hz: u32) -> u16 {
        600 - (hz.abs_diff(106_000) / 20) as u16
    }

    // A board where the mister was just turned on, up to the first point.
    fn sweeping() -> Sim {
        let mut sim = Sim::new();
        sim.board.set_mist_frequency(110_500);
        sim.board.request_mist(true);
        while sim.step().mist_frequency_hz == 110_500 {}
        sim
    }

    #[test]
    fn sweep_measures_every_frequency() {
        let mut sim = Sim::new();
        sim.board.set_mist_frequency(110_500);
        sim.board.request_mist(true);
        while !sim.step().mist {}
        let start = sim.now;
        assert_eq!(sim.status().mist_sweep, None);

        let mut driven = vec![];
        while sim.status().mist_sweep.is_none() {
            let out = sim.board.outputs(sim.now);
            assert!(out.mist);
            assert_eq!(sim.board.mist_frequency_hz(), 110_500);
            if out.mist_frequency_hz != 110_500 {
                assert!(sim.now - start >= DISC_SETTLE);
                driven.push(out.mist_frequency_hz);
            }
            sim.inputs.disc_i_mv = resonant_i_mv(out.mist_frequency_hz);
            sim.step();
        }
        let expected: Vec<u32> = (102..=114).map(|khz| khz * 1000).collect();
        assert_eq!(driven, expected);
        assert!(sim.now - start < Duration::from_millis(400));

        let sweep = sim.status().mist_sweep.unwrap();
        let measured: Vec<u32> = sweep.points.iter().map(|p| p.hz).collect();
        assert_eq!(measured, expected);
        assert_eq!((sweep.peak_hz, sweep.peak_ma), (106_000, 30.0));
        assert_near(sweep.points[0].ma, 20.0, 1e-3);
        assert_near(sweep.points[0].vpk, 84.5, 0.1);

        // Once per misting, then back to the configured frequency.
        for _ in 0..1000 {
            assert_eq!(sim.step().mist_frequency_hz, 110_500);
        }
        assert_eq!(sim.status().mist_sweep, Some(sweep));
        sim.board.request_mist(false);
        sim.step();
        assert!(sim.status().mist_sweep.is_some());
        sim.board.request_mist(true);
        sim.step();
        assert_eq!(sim.status().mist_sweep, None);
        sim.run(1.0);
        assert!(sim.status().mist_sweep.is_some());
    }

    #[test]
    fn sweep_stops_with_the_mister() {
        type Stop = fn(&mut Sim);
        let stops: [Stop; 3] = [
            |sim| sim.board.request_mist(false),
            |sim| sim.inputs.vin_sense_mv = VIN_5V,
            |sim| {
                sim.inputs.water_pin_high = false;
                sim.board.water.disagree = WATER_DEBOUNCE;
            },
        ];
        for stop in stops {
            let mut sim = sweeping();
            sim.run(0.1);
            stop(&mut sim);
            for _ in 0..50 {
                let out = sim.step();
                assert!(!out.mist);
                assert_eq!(out.mist_frequency_hz, 110_500);
            }
            assert_eq!(sim.status().mist_sweep, None);
        }
    }

    #[test]
    fn faults_are_caught_during_sweep() {
        for (vpk, i, fault) in [
            (2940, 630, MistFault::HighVoltage),
            (1940, 3280, MistFault::HighCurrent),
            (490, 0, MistFault::LowVoltage),
        ] {
            let mut sim = sweeping();
            sim.run(0.1);
            sim.inputs.disc_vpk_mv = vpk;
            sim.inputs.disc_i_mv = i;
            for n in 1..=DISC_FAULT_SAMPLES {
                let out = sim.step();
                assert_eq!(out.mist_frequency_hz, 110_500);
                assert_eq!(out.mist, n < DISC_FAULT_SAMPLES);
            }
            assert_eq!(sim.status().mist_fault, Some(fault));
            assert_eq!(sim.status().mist_sweep, None);
        }
    }

    #[test]
    fn bad_reading_at_another_frequency_only_stops_the_sweep() {
        let mut sim = sweeping();
        for _ in 0..500 {
            let hz = sim.board.outputs(sim.now).mist_frequency_hz;
            sim.inputs.disc_vpk_mv = if hz == 104_000 { 2800 } else { 1940 };
            assert!(sim.step().mist);
        }
        let status = sim.status();
        assert_eq!((status.mist_fault, status.mist_sweep), (None, None));
    }

    #[test]
    fn missing_disc_is_never_swept() {
        let mut sim = Sim::new();
        sim.inputs.disc_vpk_mv = 2940;
        sim.board.request_mist(true);
        for _ in 0..500 {
            assert_eq!(sim.step().mist_frequency_hz, 108_000);
        }
        assert_eq!(sim.status().mist_fault, Some(MistFault::HighVoltage));
    }

    #[test]
    fn frequency_change_during_sweep_applies_after_it() {
        let mut sim = sweeping();
        sim.board.set_mist_frequency(105_500);
        assert_eq!(sim.board.outputs(sim.now).mist_frequency_hz, 102_000);
        assert_eq!(sim.run(1.0).mist_frequency_hz, 105_500);
        assert_eq!(sim.status().mist_sweep.unwrap().points.len(), 13);
        // out of range
        sim.board.set_mist_frequency(200_000);
        assert_eq!(sim.step().mist_frequency_hz, 114_000);
    }

    // There is intentionally no limit on misting time.
    #[test]
    fn mister_runs_indefinitely() {
        let mut sim = Sim::running();
        assert!(sim.run(4.0 * 3600.0).mist);
    }

    #[test]
    fn fan_speed() {
        let mut sim = Sim::running();
        for (speed, expected) in [(1.0, 1.0), (0.5, 0.5), (0.0, 0.2)] {
            sim.board.set_fan_speed(speed);
            assert_eq!(sim.step().fan, Some(expected));
        }
        sim.board.request_fan(false);
        assert_eq!(sim.step().fan, None);

        assert_eq!(fan_pwm_duty(Some(1.0)), 0.0);
        assert_near(fan_pwm_duty(Some(0.2)), 0.8, 1e-6);
        assert_eq!(fan_pwm_duty(None), 0.0);
    }

    #[test]
    fn fan_stall() {
        let mut sim = Sim::running();
        sim.run(6.0);
        assert!(!sim.board.tach.stalled);
        sim.inputs.tach_pulses = 0;
        sim.run(5.0);
        assert!(sim.board.tach.stalled);
        assert_eq!(sim.status().fan_rpm, Some(0.0));
        assert!(sim.board.outputs(sim.now).fan.is_some());

        sim.board.request_fan(false);
        sim.step();
        assert_eq!(sim.status().fan_rpm, None);
    }

    #[test]
    fn failed_adc_reads_are_safe() {
        let mut sim = Sim::running();
        sim.inputs.vin_sense_mv = 0;
        assert!(!sim.step().hv_en);
    }

    #[test]
    fn state_json() {
        use crate::terrarium::{FakeTerrarium, get_terrarium_state};
        use crate::types::TerrariumState;

        // Version 1 boards keep the same format, and old responses still parse.
        let mut fake = FakeTerrarium::new();
        let v1 = serde_json::to_string(&get_terrarium_state(&mut fake)).unwrap();
        assert_eq!(
            v1,
            r#"{"actuators":{"lights":0.0,"mist":false,"fans":false},"sensors":{"temp":22.0,"humid":0.8},"cpu_temp":null}"#
        );
        let state: TerrariumState = serde_json::from_str(&v1).unwrap();
        assert_eq!(state.hardware, None);

        let mut sim = Sim::running();
        sim.inputs.disc_i_mv = 3280;
        sim.run(0.1);
        fake.state.hardware = Some(sim.status());
        let v2 = serde_json::to_string(&get_terrarium_state(&mut fake)).unwrap();
        assert!(v2.contains(r#""mist_fault":"high_current""#), "{v2}");
        assert!(v2.contains(r#""peak_ma":31.5,"points":[{"hz":102000,"ma":31.5,"#));
        let state: TerrariumState = serde_json::from_str(&v2).unwrap();
        assert_eq!(state.hardware, fake.state.hardware);
    }
}
