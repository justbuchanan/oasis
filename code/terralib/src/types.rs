use anyhow::anyhow;
use serde::{Deserialize, Serialize};

#[derive(Serialize, Deserialize, PartialEq, Eq, Hash, Debug, Copy, Clone)]
#[serde(rename_all = "lowercase")]
pub enum Actuator {
    Lights,
    Fans,
    Mist,
}

#[derive(Clone, Copy, Serialize, Deserialize, Default)]
pub struct SensorValues {
    // Temperature in degrees Celsius
    pub temp: f32,
    // Relative humidity - a value between 0.0 and 1.0
    pub humid: f32,
}

#[derive(Clone, Copy, Serialize, Deserialize, Debug, PartialEq, Default)]
pub struct ActuatorValues {
    pub lights: f32,
    pub mist: bool,
    pub fans: bool,
}

// Why the mister was turned off.
#[derive(Clone, Copy, Serialize, Deserialize, Debug, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum MistFault {
    // The disc is probably shorted.
    HighCurrent,
    // The disc is probably unplugged.
    HighVoltage,
    // The disc is shorted or the driver isn't working.
    LowVoltage,
}

// One step of a MistSweep.
#[derive(Clone, Copy, Serialize, Deserialize, Debug, PartialEq)]
pub struct SweepPoint {
    pub hz: u32,
    // Average supply current of the disc driver, in mA.
    pub ma: f32,
    // Peak voltage of the disc driver, in volts.
    pub vpk: f32,
}

// How the mister disc responds to different drive frequencies.
#[derive(Clone, Serialize, Deserialize, Debug, PartialEq)]
pub struct MistSweep {
    // The point with the most current.
    pub peak_hz: u32,
    pub peak_ma: f32,
    pub points: Vec<SweepPoint>,
}

// Readings that only version 2 boards have.
#[derive(Clone, Serialize, Deserialize, Debug, PartialEq, Default)]
#[serde(default)]
pub struct HardwareStatus {
    // Supply voltage from USB.
    pub vin: f32,
    // False if the USB supply can't power the lights, fan, and mister.
    pub power_ok: bool,
    // Actual brightness, after fades and limits.
    pub light_output: f32,
    // True if each LED's brightness can be set separately.
    pub separate_leds: bool,
    // Below 1 when the lights are dimmed because the LEDs are hot or their
    // temperature is unknown.
    pub light_limit: f32,
    // Temperature of the LED board in Celsius. On one-board terrariums, this is an
    // estimate for the hottest LED. None if the sensor doesn't work.
    pub led_temp: Option<f32>,
    // None if the fan is off or was just turned on.
    pub fan_rpm: Option<f32>,
    pub water_low: bool,
    pub mist_fault: Option<MistFault>,
    // From the start of the latest misting. None if it didn't finish.
    pub mist_sweep: Option<MistSweep>,
}

#[derive(Clone, Serialize, Deserialize)]
pub struct TerrariumState {
    pub actuators: ActuatorValues,
    // TODO: use Result for the below two?
    pub sensors: Option<SensorValues>,
    pub cpu_temp: Option<f32>,
    // Left out for version 1 boards.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub hardware: Option<HardwareStatus>,
}

#[derive(Serialize, Deserialize, PartialEq, Debug, Copy, Clone)]
#[serde(untagged)]
pub enum ActuatorValue {
    Bool(bool),
    Float(f32),
}

// Represents a temporary override of a single actuator. For example "set the
// lights to 0.75 for 60 seconds".
#[derive(Serialize, Deserialize, PartialEq, Debug, Copy, Clone)]
pub struct ActuatorOverride {
    pub actuator: Actuator,
    pub value: ActuatorValue,
    pub duration_secs: u32,
}

impl ActuatorOverride {
    pub fn validate(&self) -> anyhow::Result<()> {
        match (self.actuator, self.value) {
            (Actuator::Lights, ActuatorValue::Float(l)) if !(0.0..=1.0).contains(&l) => {
                Err(anyhow!("Lights value should be between 0 and 1, got {l}"))
            }
            (Actuator::Lights, ActuatorValue::Float(_)) => Ok(()),
            (Actuator::Lights, _) => Err(anyhow!("Expected float for lights")),
            (Actuator::Mist | Actuator::Fans, ActuatorValue::Bool(_)) => Ok(()),
            (Actuator::Mist, _) => Err(anyhow!("Expected bool for mist")),
            (Actuator::Fans, _) => Err(anyhow!("Expected bool for fans")),
        }
    }
}

#[derive(Serialize, Deserialize, PartialEq, Debug)]
pub struct ActuatorOverrideSet {
    pub updates: Vec<ActuatorOverride>,
}
