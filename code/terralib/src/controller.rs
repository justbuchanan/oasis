use crate::config::{TerrariumConfig, TerrariumConfigUpdate, Update};
use crate::terrarium::Terrarium;
use crate::types::{Actuator, ActuatorOverrideSet, ActuatorValue, ActuatorValues};
use anyhow::anyhow;
use embassy_time::Timer;
use std::collections::HashMap;
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

// Max amount of time that a control override can specify is 30 minutes.
const MAX_OVERRIDE_DURATION_SECS: u32 = 30 * 60;

const DEFAULT_TIMEZONE: &'static str = "America/Los_Angeles";

// The clock starts at the unix epoch when the terrarium is powered on and is
// wrong until it syncs over the network. Any time before this (2025-01-01)
// means that it hasn't synced yet.
const MIN_VALID_UNIX_TIME_SECS: i64 = 1_735_689_600;

struct ActiveOverride {
    value: ActuatorValue,
    end: Instant,
}

// The TerrariumController manages the terrarium hardware and its configuration
// (schedule). It handles executing the schedule and managing overrides
// (temporary controls). Note that although wifi details are part of
// TerrariumConfig, wifi management is handled external to the controller.
pub struct TerrariumController {
    terrarium: Arc<Mutex<dyn Terrarium + Send>>,
    config: TerrariumConfig,
    active_overrides: HashMap<Actuator, ActiveOverride>,
    external_light_control: bool,
}

impl TerrariumController {
    pub fn new(terrarium: Arc<Mutex<dyn Terrarium + Send>>, config: TerrariumConfig) -> Self {
        Self {
            terrarium,
            config,
            active_overrides: HashMap::new(),
            external_light_control: false,
        }
    }

    // Tell the controller not to touch the lights until release_lights() is
    // later called. This is used by the hard reset functionality to take
    // control of the lights.
    pub fn takeover_lights(&mut self) {
        if self.external_light_control {
            panic!("Lights are already externally-controlled");
        }
        self.external_light_control = true;
    }

    pub fn release_lights(&mut self) {
        self.external_light_control = false;
    }

    pub fn terrarium(&self) -> Arc<Mutex<dyn Terrarium>> {
        self.terrarium.clone()
    }

    pub fn config(&self) -> &TerrariumConfig {
        &self.config
    }

    pub fn update_config(&mut self, update: &TerrariumConfigUpdate) -> anyhow::Result<()> {
        // validate updates first - we don't want to fail halfway through the
        // update and end up with an inconsistent state. If the update is bad,
        // fail early.
        update.validate()?;

        update.name.apply(&mut self.config.name);
        update.wifi.apply(&mut self.config.wifi);
        update.timezone.apply(&mut self.config.timezone);
        update.influxdb.apply(&mut self.config.influxdb);
        update
            .mist_frequency_hz
            .apply(&mut self.config.mist_frequency_hz);
        update.fan_speed.apply(&mut self.config.fan_speed);
        update.light_levels.apply(&mut self.config.light_levels);

        match &update.schedule {
            Update::Set(schedule_update) => self
                .config
                .schedule
                .get_or_insert_default()
                .update(schedule_update),
            Update::Clear => self.config.schedule = None,
            Update::NoChange => {}
        };

        Ok(())
    }

    pub fn run(&mut self) -> anyhow::Result<()> {
        self.run_at(jiff::Timestamp::now())
    }

    fn run_at(&mut self, now: jiff::Timestamp) -> anyhow::Result<()> {
        self.terrarium.lock().unwrap().update();

        let t = now.to_zoned(self.get_timezone()).time();

        let mut act_val = ActuatorValues::default();

        if let Some(schedule) = &self.config.schedule {
            // Turn on actuators based on the configured schedule.
            act_val = schedule.evaluate(t);

            // Don't mist at the wrong time of day. Lights and fans still
            // follow the schedule, so that a terrarium that's never connected
            // to the internet gets light.
            if now.as_second() < MIN_VALID_UNIX_TIME_SECS {
                act_val.mist = false;
            }

            // Automatic misting based on humidity_setpoint
            //
            // TODO: this implementation is very simplistic and could be improved a lot
            // - humidity readings lag partially due to the placement of the sensor and lack of air movement.
            // - periodically turning on the fans could help the sensor to get an accurate reading more often
            // - we should add some rate-limiting i.e. "mist for a maximum of one minute straight every ten minutes"
            if schedule.auto_mist_enabled {
                if let Some(setpoint) = schedule.humidity_setpoint {
                    match self.terrarium.lock().unwrap().read_sensors() {
                        Some(sensor_values) => {
                            if sensor_values.humid < setpoint {
                                act_val.mist = true; // Turn mist ON if below setpoint
                            }
                        }
                        None => {
                            log::warn!("Failed to read sensors for auto-mist control.");
                        }
                    }
                }
            }
        }

        // Remove expired overrides / temporary controls, then use the rest in
        // place of whatever is configured in the schedule.
        let instant_now = Instant::now();
        self.active_overrides.retain(|_, o| instant_now <= o.end);
        for (actuator, o) in &self.active_overrides {
            match (actuator, o.value) {
                (Actuator::Lights, ActuatorValue::Float(l)) => act_val.lights = l,
                (Actuator::Mist, ActuatorValue::Bool(m)) => act_val.mist = m,
                (Actuator::Fans, ActuatorValue::Bool(f)) => act_val.fans = f,
                _ => {} // handle_control_cmd() rejects mismatched types
            }
        }

        let mut terrarium = self.terrarium.lock().unwrap();
        terrarium.set_light_levels(self.config.light_levels());
        if !self.external_light_control && act_val.lights != terrarium.get_lights() {
            terrarium.set_lights_with_fade(act_val.lights, 100);
        }
        // Set the frequency first so that the mister never starts at the wrong one.
        let mist_frequency = self.config.mist_frequency_hz();
        if mist_frequency != terrarium.get_mist_frequency() {
            terrarium.set_mist_frequency(mist_frequency);
        }
        terrarium.set_mist(act_val.mist);
        terrarium.set_fan_speed(self.config.fan_speed());
        terrarium.set_fans(act_val.fans);

        Ok(())
    }

    // A control command specifies overrides to apply to the lights, fans,
    // and/or mister. This function adds them to active_overrides, but they are
    // not actually executed until the next call to run().
    pub fn handle_control_cmd(&mut self, update_data: &ActuatorOverrideSet) -> anyhow::Result<()> {
        if update_data.updates.is_empty() {
            return Err(anyhow!("Empty control request"));
        }

        // Validate everything first so that a rejected command has no effect.
        for ud in &update_data.updates {
            ud.validate()?;
        }

        let now = Instant::now();
        for ud in &update_data.updates {
            let duration_secs = ud.duration_secs.min(MAX_OVERRIDE_DURATION_SECS);
            self.active_overrides.insert(
                ud.actuator,
                ActiveOverride {
                    value: ud.value,
                    end: now + Duration::from_secs(duration_secs.into()),
                },
            );
        }

        Ok(())
    }

    // Uses the configured timezone if possible, otherwise defaults to US West Coast time.
    fn get_timezone(&self) -> jiff::tz::TimeZone {
        self.config
            .timezone
            .as_ref()
            .and_then(|tz_name| {
                jiff::tz::TimeZone::get(tz_name)
                    .map_err(|err| {
                        log::warn!("Invalid timezone: '{}', {}", tz_name, err);
                        err
                    })
                    .ok()
            })
            .unwrap_or_else(|| {
                jiff::tz::TimeZone::get(DEFAULT_TIMEZONE)
                    .expect("Default timezone should always be valid")
            })
    }
}

#[embassy_executor::task]
pub async fn terrarium_controller_main_loop(controller: Arc<Mutex<TerrariumController>>) {
    loop {
        Timer::after(embassy_time::Duration::from_millis(1)).await;

        if let Err(err) = controller.lock().unwrap().run() {
            log::error!("Terrarium run() errored with: {err}");
        }
    }
}

#[cfg(test)]
mod controller {
    use super::*;
    use crate::config::{Schedule, WifiDetails};
    use crate::terrarium::FakeTerrarium;
    use crate::types::ActuatorOverride;

    fn control_cmd(overrides: &[(Actuator, ActuatorValue)]) -> ActuatorOverrideSet {
        let updates = overrides
            .iter()
            .map(|&(actuator, value)| ActuatorOverride {
                actuator,
                value,
                duration_secs: 60,
            })
            .collect();
        ActuatorOverrideSet { updates }
    }

    #[test]
    fn update_config() {
        let mut cfg = TerrariumConfig::default();
        cfg.name = Some("foo".to_string());
        cfg.wifi = Some(WifiDetails {
            ssid: "ssid1".to_string(),
            password: "password1".to_string(),
        });
        let mut ctl = TerrariumController::new(Arc::new(Mutex::new(FakeTerrarium::new())), cfg);

        let mut cfg_update = TerrariumConfigUpdate::default();
        cfg_update.name = Update::Set("bar".to_string());
        assert!(ctl.update_config(&cfg_update).is_ok());

        assert_eq!(
            ctl.config.wifi,
            Some(WifiDetails {
                ssid: "ssid1".to_string(),
                password: "password1".to_string(),
            })
        );
        assert_eq!(ctl.config.name, Some("bar".to_string()));
    }

    #[test]
    fn basic() {
        let mut ctl = TerrariumController::new(
            Arc::new(Mutex::new(FakeTerrarium::new())),
            TerrariumConfig::default(),
        );
        assert!(!ctl.terrarium().lock().unwrap().get_mist());
        assert!(!ctl.terrarium().lock().unwrap().get_fans());
        assert_eq!(ctl.terrarium().lock().unwrap().get_lights(), 0.0);
        let ud = ActuatorOverrideSet {
            updates: vec![
                ActuatorOverride {
                    actuator: Actuator::Mist,
                    value: ActuatorValue::Bool(true),
                    duration_secs: 5,
                },
                ActuatorOverride {
                    actuator: Actuator::Fans,
                    value: ActuatorValue::Bool(true),
                    duration_secs: 10,
                },
                ActuatorOverride {
                    actuator: Actuator::Lights,
                    value: ActuatorValue::Float(0.7),
                    duration_secs: 15,
                },
            ],
        };
        assert!(ctl.handle_control_cmd(&ud).is_ok());
        assert!(ctl.run().is_ok());
        assert!(ctl.terrarium().lock().unwrap().get_mist());
        assert!(ctl.terrarium().lock().unwrap().get_fans());
        assert_eq!(ctl.terrarium().lock().unwrap().get_lights(), 0.7);
    }

    #[test]
    fn mist_frequency() {
        let terrarium = Arc::new(Mutex::new(FakeTerrarium::new()));
        let cfg = TerrariumConfig {
            mist_frequency_hz: Some(105_000),
            ..TerrariumConfig::default()
        };
        let mut ctl = TerrariumController::new(terrarium.clone(), cfg);
        let mut update = |json: &str| {
            let res = ctl.update_config(&serde_json::from_str(json).unwrap());
            ctl.run().unwrap();
            (res.is_ok(), terrarium.lock().unwrap().get_mist_frequency())
        };

        // saved value is used at startup
        assert_eq!(update("{}"), (true, 105_000));
        assert_eq!(update(r#"{"mist_frequency_hz":110500}"#), (true, 110_500));
        // rejected, keeps the previous value
        assert_eq!(update(r#"{"mist_frequency_hz":120000}"#), (false, 110_500));
        // back to default
        assert_eq!(update(r#"{"mist_frequency_hz":null}"#), (true, 108_000));
    }

    #[test]
    fn fan_speed() {
        let terrarium = Arc::new(Mutex::new(FakeTerrarium::new()));
        let mut ctl = TerrariumController::new(terrarium.clone(), TerrariumConfig::default());
        let mut update = |json: &str| {
            let res = ctl.update_config(&serde_json::from_str(json).unwrap());
            ctl.run().unwrap();
            (res.is_ok(), terrarium.lock().unwrap().fan_speed)
        };

        assert_eq!(update("{}"), (true, 1.0));
        assert_eq!(update(r#"{"fan_speed":0.4}"#), (true, 0.4));
        assert_eq!(update(r#"{"fan_speed":1.1}"#), (false, 0.4));
        assert_eq!(update(r#"{"fan_speed":null}"#), (true, 1.0));
    }

    #[test]
    fn light_levels() {
        let terrarium = Arc::new(Mutex::new(FakeTerrarium::new()));
        let mut ctl = TerrariumController::new(terrarium.clone(), TerrariumConfig::default());
        let mut update = |json: &str| {
            let res = ctl.update_config(&serde_json::from_str(json).unwrap());
            ctl.run().unwrap();
            (res.is_ok(), terrarium.lock().unwrap().light_levels)
        };

        let levels = [0.0, 0.25, 0.5, 0.75, 1.0];
        assert_eq!(update("{}"), (true, [1.0; 5]));
        assert_eq!(
            update(r#"{"light_levels":[0,0.25,0.5,0.75,1]}"#),
            (true, levels)
        );
        // rejected, keeps the previous values
        assert_eq!(update(r#"{"light_levels":[0,0,0,0,1.5]}"#), (false, levels));
        assert_eq!(update(r#"{"light_levels":null}"#), (true, [1.0; 5]));
        assert!(
            serde_json::from_str::<TerrariumConfigUpdate>(r#"{"light_levels":[1,1]}"#).is_err()
        );
    }

    #[test]
    fn invalid_type() {
        let mut ctl = TerrariumController::new(
            Arc::new(Mutex::new(FakeTerrarium::new())),
            TerrariumConfig::default(),
        );
        let ud = ActuatorOverrideSet {
            updates: vec![ActuatorOverride {
                actuator: Actuator::Mist,
                value: ActuatorValue::Float(1000.0),
                duration_secs: 100,
            }],
        };
        let result = ctl.handle_control_cmd(&ud);
        assert!(result.is_err());
        assert_eq!(result.unwrap_err().to_string(), "Expected bool for mist",);
    }

    #[test]
    fn rejected_control_cmd_has_no_effect() {
        let terrarium = Arc::new(Mutex::new(FakeTerrarium::new()));
        let mut ctl = TerrariumController::new(terrarium.clone(), TerrariumConfig::default());
        let cmd = control_cmd(&[
            (Actuator::Mist, ActuatorValue::Bool(true)),
            (Actuator::Lights, ActuatorValue::Float(2.0)),
        ]);
        assert!(ctl.handle_control_cmd(&cmd).is_err());
        ctl.run().unwrap();
        assert!(!terrarium.lock().unwrap().get_mist());
    }

    #[test]
    fn expired_override_is_removed() {
        let terrarium = Arc::new(Mutex::new(FakeTerrarium::new()));
        let mut ctl = TerrariumController::new(terrarium.clone(), TerrariumConfig::default());
        ctl.handle_control_cmd(&control_cmd(&[(Actuator::Fans, ActuatorValue::Bool(true))]))
            .unwrap();
        ctl.run().unwrap();
        assert!(terrarium.lock().unwrap().get_fans());

        ctl.active_overrides.get_mut(&Actuator::Fans).unwrap().end =
            Instant::now() - Duration::from_millis(1);
        ctl.run().unwrap();
        assert!(!terrarium.lock().unwrap().get_fans());
        assert!(ctl.active_overrides.is_empty());
    }

    #[test]
    fn no_scheduled_mist_until_clock_is_set() {
        let terrarium = Arc::new(Mutex::new(FakeTerrarium::new()));
        let mut ctl = TerrariumController::new(
            terrarium.clone(),
            TerrariumConfig::new_with_reasonable_defaults(),
        );

        // The epoch is 4pm in the default timezone, when misting is scheduled.
        ctl.run_at(jiff::Timestamp::UNIX_EPOCH).unwrap();
        assert!(!terrarium.lock().unwrap().get_mist());
        assert_eq!(terrarium.lock().unwrap().get_lights(), 0.7);

        // temporary controls still work
        ctl.handle_control_cmd(&control_cmd(&[(Actuator::Mist, ActuatorValue::Bool(true))]))
            .unwrap();
        ctl.run_at(jiff::Timestamp::UNIX_EPOCH).unwrap();
        assert!(terrarium.lock().unwrap().get_mist());
        ctl.active_overrides.clear();

        ctl.run_at("2026-01-15T16:00:10-08:00".parse().unwrap())
            .unwrap();
        assert!(terrarium.lock().unwrap().get_mist());
        ctl.run_at("2026-01-15T17:00:00-08:00".parse().unwrap())
            .unwrap();
        assert!(!terrarium.lock().unwrap().get_mist());
    }

    #[test]
    fn test_auto_mist() {
        let terrarium = Arc::new(Mutex::new(FakeTerrarium::new()));
        let cfg = TerrariumConfig {
            schedule: Some(Schedule {
                auto_mist_enabled: true,
                humidity_setpoint: Some(0.8),
                ..Schedule::default()
            }),
            ..TerrariumConfig::default()
        };
        let mut ctl = TerrariumController::new(terrarium.clone(), cfg);
        // start at humidity 0.5
        terrarium
            .lock()
            .unwrap()
            .state
            .sensors
            .as_mut()
            .unwrap()
            .humid = 0.5;
        ctl.run().unwrap();
        assert!(
            terrarium.lock().unwrap().get_mist(),
            "Mist should be on when humidity is low"
        );

        terrarium
            .lock()
            .unwrap()
            .state
            .sensors
            .as_mut()
            .unwrap()
            .humid = 0.81;
        ctl.run().unwrap();
        assert!(
            !terrarium.lock().unwrap().get_mist(),
            "Mist should be off when humidity is high"
        );
    }
}

#[cfg(test)]
mod json_format {
    use super::*;
    use crate::types::ActuatorOverride;

    #[test]
    fn serialize() {
        let data = ActuatorOverrideSet {
            updates: vec![
                ActuatorOverride {
                    actuator: Actuator::Mist,
                    value: ActuatorValue::Bool(true),
                    duration_secs: 10,
                },
                ActuatorOverride {
                    actuator: Actuator::Lights,
                    value: ActuatorValue::Float(0.5),
                    duration_secs: 15,
                },
            ],
        };

        assert_eq!(
            serde_json::to_string(&data).unwrap(),
            "{\"updates\":[{\"actuator\":\"mist\",\"value\":true,\"duration_secs\":10},{\"actuator\":\"lights\",\"value\":0.5,\"duration_secs\":15}]}".to_string()
        );
    }
}
