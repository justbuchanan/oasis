//! The demoserver implements the same http interface as the esp32 program, but
//! runs on linux so some things can be tested without having to run on the
//! esp32.
//!
//! usage: demoserver [v2|one-board]  (acts like a version 2 board, or one that also
//! has the LEDs on it)

use axum::{
    Json, Router,
    extract::State,
    http::StatusCode,
    response::Html,
    routing::{get, post},
};
use std::sync::{Arc, Mutex};
use std::time::Duration;
use terralib::config::{TerrariumConfig, TerrariumConfigUpdate, WifiDetails};
use terralib::controller::TerrariumController;
use terralib::terrarium::{FakeTerrarium, get_terrarium_state, print_terrarium_info};
use terralib::types::{ActuatorOverrideSet, HardwareStatus, TerrariumState};

const INDEX_HTML: &str = include_str!("../../esp32/src/oasis/index.html");

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    stderrlog::new()
        .module(module_path!())
        .verbosity(log::Level::Info)
        .init()?;

    log::info!("Starting oasis demoserver...");

    let mut terrarium = FakeTerrarium::new();
    let board = std::env::args().nth(1);
    let one_board = board.as_deref() == Some("one-board");
    if one_board || board.as_deref() == Some("v2") {
        terrarium.state.hardware = Some(HardwareStatus {
            vin: 15.0,
            power_ok: true,
            light_limit: 1.0,
            separate_leds: one_board,
            led_temp: Some(35.0),
            ..HardwareStatus::default()
        });
    }
    let terrarium = Arc::new(Mutex::new(terrarium));
    let mut cfg = TerrariumConfig::new_with_reasonable_defaults();
    cfg.wifi = Some(WifiDetails {
        ssid: "ssid".to_string(),
        password: "password".to_string(),
    });
    cfg.name = Some("oasis".to_string());
    let controller = Arc::new(Mutex::new(TerrariumController::new(terrarium, cfg)));

    print_terrarium_info(&mut *controller.lock().unwrap().terrarium().lock().unwrap());

    let control_loop = controller.clone();
    tokio::spawn(async move {
        loop {
            if let Err(err) = control_loop.lock().unwrap().run() {
                log::error!("Terrarium run() errored with: {err}");
            }
            tokio::time::sleep(Duration::from_millis(50)).await;
        }
    });

    let app = Router::new()
        .route("/", get(root))
        .route("/state", get(state))
        .route("/control", post(control))
        .route("/config", post(update_config))
        .route("/config", get(get_config))
        .with_state(controller);

    let listener = tokio::net::TcpListener::bind("0.0.0.0:3000").await.unwrap();
    log::info!("Listening on port 3000");
    axum::serve(listener, app).await?;
    Ok(())
}

async fn root() -> Html<&'static str> {
    Html(INDEX_HTML)
}

async fn state(State(controller): State<Arc<Mutex<TerrariumController>>>) -> Json<TerrariumState> {
    Json(get_terrarium_state(
        &mut *controller.lock().unwrap().terrarium().lock().unwrap(),
    ))
}

async fn control(
    State(controller): State<Arc<Mutex<TerrariumController>>>,
    Json(cmd): Json<ActuatorOverrideSet>,
) -> Result<(), (StatusCode, String)> {
    log::info!("/control called with {cmd:?}");
    controller
        .lock()
        .unwrap()
        .handle_control_cmd(&cmd)
        .map_err(bad_request)
}

async fn update_config(
    State(controller): State<Arc<Mutex<TerrariumController>>>,
    Json(cfg_update): Json<TerrariumConfigUpdate>,
) -> Result<(), (StatusCode, String)> {
    log::info!("POST /config called with {cfg_update:?}");
    controller
        .lock()
        .unwrap()
        .update_config(&cfg_update)
        .map_err(bad_request)
}

async fn get_config(
    State(controller): State<Arc<Mutex<TerrariumController>>>,
) -> Json<TerrariumConfig> {
    log::info!("GET /config called");
    Json(controller.lock().unwrap().config().clone())
}

fn bad_request(err: anyhow::Error) -> (StatusCode, String) {
    log::error!("Request rejected: {err:?}");
    (StatusCode::BAD_REQUEST, err.to_string())
}
