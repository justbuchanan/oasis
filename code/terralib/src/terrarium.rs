use crate::config::{LED_COUNT, MIST_FREQUENCY_DEFAULT_HZ};
use crate::types::{ActuatorValues, HardwareStatus, SensorValues, TerrariumState};

// Interface for terrarium. One implementation of this is a dummy that allows
// code to be tested on your pc and one implementation runs only on the esp32
// for the real terrarium.
pub trait Terrarium {
    fn set_lights(&mut self, val: f32);
    // Like set_lights, but the LEDs are slowly faded from their current value
    // to the new one. This function returns immediately - it does not wait for
    // the fade to finish.
    //
    // TODO: implement an async version of this that continues when the fade is
    // done
    fn set_lights_with_fade(&mut self, val: f32, fade_ms: i32);
    fn get_lights(&self) -> f32;
    // Brightness of each LED relative to the others. Does nothing if the LEDs
    // can't be set separately.
    fn set_light_levels(&mut self, _levels: [f32; LED_COUNT]) {}

    fn set_mist(&mut self, on: bool);
    fn get_mist(&self) -> bool;
    // Changes the mister's drive frequency. Takes effect immediately, even if
    // the mister is on.
    fn set_mist_frequency(&mut self, hz: u32);
    fn get_mist_frequency(&self) -> u32;

    fn set_fans(&mut self, on: bool);
    fn get_fans(&self) -> bool;
    // Speed to use when the fans are on, from 0 to 1. Version 1 boards can only
    // turn them on and off.
    fn set_fan_speed(&mut self, _speed: f32) {}

    // Checks the hardware and reacts to it, e.g. dims hot LEDs. The controller
    // calls this constantly, no matter what is controlling the lights.
    fn update(&mut self) {}

    // None for version 1 boards.
    fn hardware_status(&self) -> Option<HardwareStatus> {
        None
    }

    // TODO: make this return a Result<> since it can fail
    fn read_sensors(&mut self) -> Option<SensorValues>;

    fn read_cpu_temp(&mut self) -> Option<f32>;
}

pub fn print_terrarium_info(t: &mut dyn Terrarium) {
    let ts = get_terrarium_state(t);
    print_terrarium_state(&ts);
}

// Temperature conversion.
fn c_to_f(c: f32) -> f32 {
    c * 1.8 + 32.0
}

pub fn print_terrarium_state(ts: &TerrariumState) {
    println!("Lights: {:.1}", ts.actuators.lights);
    println!("Mist:   {}", ts.actuators.mist);
    println!("Fans:    {}", ts.actuators.fans);
    if let Some(sens) = ts.sensors {
        println!("Temp:   {:.1}C/{:.1}F", sens.temp, c_to_f(sens.temp));
        println!("Humid:  {:.1}%", sens.humid * 100.0);
    } else {
        println!("<sensor read error>");
    }
    if let Some(temp) = ts.cpu_temp {
        println!("CPU Temp: {:.1}C/{:.1}F", temp, c_to_f(temp));
    } else {
        println!("<cpu temp unknown>");
    }
    if let Some(hw) = &ts.hardware {
        print_hardware_status(hw);
    }
}

fn print_hardware_status(hw: &HardwareStatus) {
    println!("USB:    {:.1}V", hw.vin);
    if !hw.power_ok {
        println!("<USB supply is too weak for the lights, fans, and mister>");
    }
    match hw.led_temp {
        Some(temp) => println!("LED Temp: {:.1}C/{:.1}F", temp, c_to_f(temp)),
        None => println!("<LED temp unknown>"),
    }
    if hw.light_limit < 1.0 {
        println!("<lights limited to {:.0}%>", hw.light_limit * 100.0);
    }
    if let Some(rpm) = hw.fan_rpm {
        println!("Fan speed: {rpm:.0} rpm");
    }
    println!("Water:  {}", if hw.water_low { "low" } else { "ok" });
    if let Some(fault) = hw.mist_fault {
        println!("<mister fault: {fault:?}>");
    }
    if let Some(sweep) = &hw.mist_sweep {
        println!(
            "Mister peak: {:.1} mA at {:.1} kHz",
            sweep.peak_ma,
            sweep.peak_hz as f32 / 1000.0
        );
    }
}

pub fn get_terrarium_state(t: &mut dyn Terrarium) -> TerrariumState {
    TerrariumState {
        actuators: ActuatorValues {
            lights: t.get_lights(),
            mist: t.get_mist(),
            fans: t.get_fans(),
        },
        sensors: t.read_sensors(),
        cpu_temp: t.read_cpu_temp(),
        hardware: t.hardware_status(),
    }
}

// FakeTerrarium implements the Terrarium interface and is used for testing.
pub struct FakeTerrarium {
    pub state: TerrariumState,
    pub mist_frequency: u32,
    pub fan_speed: f32,
    pub light_levels: [f32; LED_COUNT],
}

impl FakeTerrarium {
    pub fn new() -> Self {
        Self {
            state: TerrariumState {
                actuators: ActuatorValues::default(),
                sensors: Some(SensorValues {
                    temp: 22.0,
                    humid: 0.8,
                }),
                cpu_temp: None,
                hardware: None,
            },
            mist_frequency: MIST_FREQUENCY_DEFAULT_HZ,
            fan_speed: 1.0,
            light_levels: [1.0; LED_COUNT],
        }
    }
}

impl Default for FakeTerrarium {
    fn default() -> Self {
        Self::new()
    }
}

impl Terrarium for FakeTerrarium {
    fn set_lights(&mut self, val: f32) {
        self.set_lights_with_fade(val, 0);
    }
    fn set_lights_with_fade(&mut self, val: f32, _fade_ms: i32) {
        self.state.actuators.lights = val;
    }
    fn get_lights(&self) -> f32 {
        self.state.actuators.lights
    }
    fn set_light_levels(&mut self, levels: [f32; LED_COUNT]) {
        self.light_levels = levels;
    }

    fn set_mist(&mut self, on: bool) {
        self.state.actuators.mist = on;
    }
    fn get_mist(&self) -> bool {
        self.state.actuators.mist
    }
    fn set_mist_frequency(&mut self, hz: u32) {
        self.mist_frequency = hz;
    }
    fn get_mist_frequency(&self) -> u32 {
        self.mist_frequency
    }

    fn set_fans(&mut self, on: bool) {
        self.state.actuators.fans = on;
    }
    fn get_fans(&self) -> bool {
        self.state.actuators.fans
    }
    fn set_fan_speed(&mut self, speed: f32) {
        self.fan_speed = speed;
    }

    fn hardware_status(&self) -> Option<HardwareStatus> {
        self.state.hardware.clone()
    }

    fn read_sensors(&mut self) -> Option<SensorValues> {
        self.state.sensors
    }

    fn read_cpu_temp(&mut self) -> Option<f32> {
        self.state.cpu_temp
    }
}

#[cfg(test)]
mod fake_terrarium {
    use super::*;

    #[test]
    fn set_lights() {
        let t: &mut dyn Terrarium = &mut FakeTerrarium::new();
        assert_eq!(0.0, t.get_lights());
        t.set_lights(0.5);
        assert_eq!(0.5, t.get_lights());
    }
}
