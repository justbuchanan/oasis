// This file defines the command-line client program for the Oasis terrarium.
//
// This program can be used to query the state of the terrarium, configure it's
// schedule, and control its lights, mist, and fans.

use anyhow::{Context, anyhow};
use clap::{Parser, Subcommand};
use itertools::Itertools;
use mdns_sd::{ServiceDaemon, ServiceEvent};
use regex::Regex;
use reqwest::{Response, StatusCode};
use std::collections::HashSet;
use std::env;
use std::time::Duration;
use terralib::config::TerrariumConfigUpdate;
use terralib::terrarium::print_terrarium_state;
use terralib::types::{
    Actuator, ActuatorOverride, ActuatorOverrideSet, ActuatorValue, TerrariumState,
};

#[derive(Parser, Debug)]
#[command(about = "Oasis terrarium command-line client")]
struct Args {
    #[arg(long, help = "Hostname or IP address of terrarium")]
    addr: Option<String>,

    #[command(subcommand)]
    command: Commands,
}

#[derive(Subcommand, Debug)]
enum Commands {
    /// Control the lights, fans, and mister.
    Ctl {
        #[arg(
            help = "A list of actuator commands of the form <actuator>@<value>:<duration>",
            value_parser = parse_cmd,
            required = true
        )]
        overrides: Vec<ActuatorOverride>,
    },
    /// Get the temperature and humidity of the terrarium, as well as the current state of the lights, fans, and mister.
    State {
        #[arg(long, help = "If true, output is printed in json format")]
        json: bool,
    },
    /// Get or set the terrarium configuration. This includes wifi details and schedule.
    Config {
        #[arg(long)]
        config_json: Option<String>,
        #[arg(long)]
        config_file: Option<String>,
    },
    /// Scan the local network for online terrariums.
    Scan {
        #[arg(help = "How long to scan mdns for (in seconds)", value_parser = parse_duration, default_value = "10")]
        timeout: Duration,
    },
}

fn parse_duration(arg: &str) -> Result<Duration, std::num::ParseIntError> {
    let seconds = arg.parse()?;
    Ok(Duration::from_secs(seconds))
}

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    stderrlog::new()
        .module(module_path!())
        .verbosity(log::Level::Info)
        .init()
        .unwrap();

    let args = Args::parse();

    // The terrarium address can be passed by flag or environment variable. Flag
    // takes precedence. Only required for commands that connect to a specific terrarium.
    let get_url = |path: &str| {
        let addr = args
            .addr
            .clone()
            .or(env::var("OASIS_ADDR").ok())
            .context("No address specified. Either pass --addr or set OASIS_ADDR env var.")?;
        log::info!("Connecting to terrarium at '{addr}'...");
        anyhow::Ok(format!("http://{addr}{path}"))
    };
    let client = reqwest::Client::new();

    match &args.command {
        Commands::Ctl { overrides } => {
            let update_data = ActuatorOverrideSet {
                updates: overrides.clone(),
            };
            let request = client.post(get_url("/control")?).json(&update_data);
            read_response(request.send().await?).await?;
        }
        Commands::State { json } => {
            let text = read_response(client.get(get_url("/state")?).send().await?).await?;
            if *json {
                println!("{text}");
            } else {
                let state: TerrariumState = serde_json::from_str(&text)?;
                println!("Terrarium State:");
                println!("================");
                print_terrarium_state(&state);
            }
        }
        Commands::Config {
            config_json,
            config_file,
        } => {
            let new_config = match (config_json, config_file) {
                (Some(json), _) => Some(json.clone()),
                (None, Some(path)) => Some(
                    std::fs::read_to_string(path)
                        .with_context(|| format!("Failed to read '{path}'"))?,
                ),
                (None, None) => None,
            };
            if let Some(json) = new_config {
                let update: TerrariumConfigUpdate = serde_json::from_str(&json)?;
                let request = client.post(get_url("/config")?).json(&update);
                read_response(request.send().await?).await?;
            } else {
                let response = client.get(get_url("/config")?).send().await?;
                println!("{}", read_response(response).await?);
            }
        }
        Commands::Scan { timeout } => {
            // Create a daemon
            let mdns = ServiceDaemon::new().expect("Failed to create daemon");

            // Browse for a service type.
            let service_type = "_oasis_terrarium._tcp.local.";
            let receiver = mdns.browse(service_type).expect("Failed to browse");

            // Keep track of entries we've seen before to avoid printing duplicates.
            let mut found = HashSet::new();

            // Receive the browse events in sync or async. Here is
            // an example of using a thread. Users can call `receiver.recv_async().await`
            // if running in async environment.
            log::info!(
                "Scanning local network (mdns) for {}s...",
                timeout.as_secs()
            );
            std::thread::spawn(move || {
                while let Ok(event) = receiver.recv() {
                    match event {
                        ServiceEvent::ServiceResolved(full_info) => {
                            let ip = full_info
                                .get_addresses_v4()
                                .iter()
                                .exactly_one()
                                .expect("one and only one ip address")
                                .to_string();

                            let info = MdnsInfo {
                                fullname: full_info.get_fullname().into(),
                                hostname: full_info
                                    .get_hostname()
                                    .strip_suffix(".")
                                    .expect("")
                                    .into(),
                                ip,
                            };
                            let is_new = found.insert(info.clone());
                            if is_new {
                                println!(
                                    "Detected terrarium with hostname '{}', ip address: '{}'",
                                    info.hostname, info.ip
                                );
                            }
                        }
                        _other_event => {
                            // println!("Received other event: {:?}", &other_event);
                        }
                    }
                }
            });

            // Gracefully shutdown the daemon after waiting a bit.
            std::thread::sleep(*timeout);
            mdns.shutdown().unwrap();
        }
    }

    Ok(())
}

#[derive(PartialEq, Eq, Hash, Clone)]
struct MdnsInfo {
    ip: String,
    fullname: String,
    hostname: String,
}

// Returns the response body, or an error if the terrarium rejected the request.
async fn read_response(resp: Response) -> anyhow::Result<String> {
    let status = resp.status();
    let text = resp.text().await?;
    if status != StatusCode::OK {
        return Err(anyhow!("Request failed ({status}): {text}"));
    }
    Ok(text)
}

const DEFAULT_DURATION_SECS: u32 = 60;

fn parse_cmd(cmd: &str) -> anyhow::Result<ActuatorOverride> {
    let re = Regex::new(
        r"^(?<abbrev>[a-zA-Z])(@(?<value>[0-9]+(\.[0-9]+)?|\.[0-9]+))?(:(?<duration>[0-9]+(\.[0-9]+)?|\.[0-9]+))?$",
    )
    .unwrap();
    let caps = re
        .captures(cmd)
        .ok_or_else(|| anyhow!("Invalid command: '{cmd}'"))?;

    let abbrev = &caps["abbrev"];
    let actuator = match abbrev.to_lowercase().as_str() {
        "m" => Actuator::Mist,
        "l" => Actuator::Lights,
        "f" => Actuator::Fans,
        _ => return Err(anyhow!("Invalid abbreviation: '{abbrev}'")),
    };

    let value: f32 = match caps.name("value") {
        Some(value) => value.as_str().parse()?,
        // If no explicit value is given, use 1 if abbrev is uppercase, else 0.
        None if abbrev.chars().all(char::is_uppercase) => 1.0,
        None => 0.0,
    };
    let value = match actuator {
        Actuator::Lights => ActuatorValue::Float(value),
        Actuator::Mist | Actuator::Fans if value == 0.0 || value == 1.0 => {
            ActuatorValue::Bool(value == 1.0)
        }
        Actuator::Mist | Actuator::Fans => {
            return Err(anyhow!(
                "Value for '{abbrev}' should be 0 or 1, got {value}"
            ));
        }
    };

    let duration_secs = match caps.name("duration") {
        // The terrarium only takes whole seconds. Round up so that a short
        // duration doesn't turn into 0.
        Some(duration) => duration.as_str().parse::<f32>()?.ceil() as u32,
        None => DEFAULT_DURATION_SECS,
    };

    let cmd = ActuatorOverride {
        actuator,
        value,
        duration_secs,
    };
    cmd.validate()?;
    Ok(cmd)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[track_caller]
    fn check(cmd: &str, actuator: Actuator, value: ActuatorValue, duration_secs: u32) {
        assert_eq!(
            parse_cmd(cmd).unwrap(),
            ActuatorOverride {
                actuator,
                value,
                duration_secs,
            }
        );
    }

    #[track_caller]
    fn check_err(cmd: &str, message: &str) {
        assert_eq!(parse_cmd(cmd).unwrap_err().to_string(), message);
    }

    #[test]
    fn full_cmd() {
        check("m@1:2", Actuator::Mist, ActuatorValue::Bool(true), 2);
        check("f@0:2", Actuator::Fans, ActuatorValue::Bool(false), 2);
    }

    #[test]
    fn only_duration() {
        check("m:2", Actuator::Mist, ActuatorValue::Bool(false), 2);
    }

    #[test]
    fn only_value() {
        check(
            "m@1",
            Actuator::Mist,
            ActuatorValue::Bool(true),
            DEFAULT_DURATION_SECS,
        );
    }

    #[test]
    fn uppercase_abbrev() {
        check("M:2", Actuator::Mist, ActuatorValue::Bool(true), 2);
        check("L:2", Actuator::Lights, ActuatorValue::Float(1.0), 2);
    }

    #[test]
    fn decimals() {
        check("l@0.5:0.5", Actuator::Lights, ActuatorValue::Float(0.5), 1);
        check("l@.5:2.0", Actuator::Lights, ActuatorValue::Float(0.5), 2);
    }

    #[test]
    fn invalid_abbrev() {
        check_err("x:2", "Invalid abbreviation: 'x'");
    }

    #[test]
    fn invalid_command() {
        for cmd in ["", "abc", "m@", "m:", "m@:2", "l@-1"] {
            check_err(cmd, &format!("Invalid command: '{cmd}'"));
        }
    }

    #[test]
    fn invalid_value() {
        check_err("m@0.5", "Value for 'm' should be 0 or 1, got 0.5");
        check_err("f@2", "Value for 'f' should be 0 or 1, got 2");
        check_err("l@1.5", "Lights value should be between 0 and 1, got 1.5");
    }
}
