//! Color of the RGB status light in the lid. Only one-board terrariums have one.

use crate::types::HardwareStatus;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Default)]
pub enum WifiStatus {
    #[default]
    Connecting,
    // Hosting its own network, so that wifi can be set up.
    Setup,
    Connected,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Rgb {
    pub r: u8,
    pub g: u8,
    pub b: u8,
}

const fn rgb(r: u8, g: u8, b: u8) -> Rgb {
    Rgb { r, g, b }
}

// These are dim, because the board's 4.4 V regulator turns most of the light's
// power into heat.
pub const WHITE: Rgb = rgb(8, 8, 8);
pub const GREEN: Rgb = rgb(0, 12, 0);
pub const BLUE: Rgb = rgb(0, 0, 24);
pub const PURPLE: Rgb = rgb(14, 0, 18);
pub const AMBER: Rgb = rgb(22, 9, 0);
pub const RED: Rgb = rgb(24, 0, 0);

// Shows the most important thing if there are several.
pub fn status_color(hardware: &HardwareStatus, wifi: WifiStatus) -> Rgb {
    if hardware.mist_fault.is_some() || hardware.led_temp.is_none() {
        RED
    } else if !hardware.power_ok {
        AMBER
    } else if hardware.water_low {
        BLUE
    } else {
        match wifi {
            WifiStatus::Setup => PURPLE,
            WifiStatus::Connecting => WHITE,
            WifiStatus::Connected => GREEN,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::types::MistFault;

    #[test]
    fn most_important_status_wins() {
        let mut hw = HardwareStatus {
            power_ok: true,
            led_temp: Some(40.0),
            ..HardwareStatus::default()
        };
        assert_eq!(status_color(&hw, WifiStatus::Connected), GREEN);
        assert_eq!(status_color(&hw, WifiStatus::Connecting), WHITE);
        assert_eq!(status_color(&hw, WifiStatus::Setup), PURPLE);
        hw.water_low = true;
        assert_eq!(status_color(&hw, WifiStatus::Setup), BLUE);
        hw.power_ok = false;
        assert_eq!(status_color(&hw, WifiStatus::Setup), AMBER);
        hw.mist_fault = Some(MistFault::HighVoltage);
        assert_eq!(status_color(&hw, WifiStatus::Connected), RED);
        hw.mist_fault = None;
        hw.led_temp = None;
        assert_eq!(status_color(&hw, WifiStatus::Connected), RED);
    }

    #[test]
    fn colors_use_little_power() {
        for c in [WHITE, GREEN, BLUE, PURPLE, AMBER, RED] {
            assert!(c.r as u32 + c.g as u32 + c.b as u32 <= 32, "{c:?}");
        }
    }
}
