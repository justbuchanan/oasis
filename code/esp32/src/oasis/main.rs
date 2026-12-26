use embassy_executor::Spawner;
use embassy_futures::select;
use embassy_sync::blocking_mutex::raw::CriticalSectionRawMutex;
use embassy_sync::signal::Signal;
use embassy_time::{Duration, Timer};
use embedded_svc::http::server::Request;
use embedded_svc::http::{client::Client as HttpClient, Headers, Method};
use embedded_svc::io::{Read, Write};
use embedded_svc::utils::io;
use esp_idf_svc::fs::littlefs::Littlefs;
use esp_idf_svc::hal::{gpio, peripherals::Peripherals};
use esp_idf_svc::http::client::EspHttpConnection;
use esp_idf_svc::http::server::{EspHttpConnection as EspHttpServerConnection, EspHttpServer};
use esp_idf_svc::io::vfs::MountedLittlefs;
use esp_idf_svc::mdns;
use esp_idf_svc::sntp;
use esp_idf_svc::timer::EspTaskTimerService;
use esp_idf_svc::wifi;
use esp_idf_svc::wifi::{AsyncWifi, EspWifi};
use esp_idf_svc::{eventloop::EspSystemEventLoop, nvs::EspDefaultNvsPartition};
use rand::Rng;
use serde::{de::DeserializeOwned, Serialize};
use std::fs::File;
use std::sync::{Arc, Mutex};
use std::time::Instant;
use terralib::cancel_context::CancelContext;
use terralib::config::{TerrariumConfig, TerrariumConfigUpdate, Update, WifiDetails};
use terralib::controller::{terrarium_controller_main_loop, TerrariumController};
use terralib::influxdb;
use terralib::status_light::WifiStatus;
use terralib::terrarium::{get_terrarium_state, print_terrarium_info};
use terralib::types::{ActuatorOverrideSet, SensorValues, TerrariumState};
use terrarium::effects;
use terrarium::real_terrarium::RealTerrarium;
#[cfg(feature = "one-board")]
use terrarium::rgb_led::RgbLed;

const INDEX_HTML: &str = include_str!("index.html");

const CONFIG_FILE_PATH: &str = "/oasisdata/config.json";
const CONFIG_TEMP_FILE_PATH: &str = "/oasisdata/config.json.tmp";

// Need lots of stack to parse JSON
const HTTP_SERVER_STACK_SIZE: usize = 12240;

// Max payload length. Has to fit a full schedule with many entries.
const MAX_REQUEST_LEN: usize = 4096;

// If wifi credentials are configured, but there hasn't been a working
// connection for this long, restart the esp32.
const MAX_WIFI_DOWN_DURATION: std::time::Duration = std::time::Duration::from_secs(15 * 60);

// Stack size for the thread that records to influxdb.
const INFLUXDB_THREAD_STACK_SIZE: usize = 8192;

// Timeout for http requests made to influxdb.
const INFLUXDB_TIMEOUT: std::time::Duration = std::time::Duration::from_secs(5);

// Sends wifi config changes to the wifi management task, which asynchronously
// handles connecting and setting up access point mode. If there are several
// changes before the task gets to them, only the latest one matters.
static WIFI_DETAILS_SIGNAL: Signal<CriticalSectionRawMutex, Option<WifiDetails>> = Signal::new();

// For the status light.
static WIFI_STATUS: Mutex<WifiStatus> = Mutex::new(WifiStatus::Connecting);

#[embassy_executor::main]
async fn main(spawner: Spawner) {
    // It is necessary to call this function once. Otherwise some patches to the runtime
    // implemented by esp-idf-sys might not link properly. See https://github.com/esp-rs/esp-idf-template/issues/71
    esp_idf_svc::sys::link_patches();

    // Initialize logging to stdout.
    esp_idf_svc::log::EspLogger::initialize_default();

    log::info!("Oasis starting...");

    let peripherals = Peripherals::take().expect("Peripheral init should succeed");

    // setup status led
    #[cfg(esp32c3)]
    let status_led_pin = peripherals.pins.gpio7;
    #[cfg(all(esp32c6, not(feature = "one-board")))]
    let status_led_pin = peripherals.pins.gpio21;
    #[cfg(not(feature = "one-board"))]
    let mut status_led =
        gpio::PinDriver::output(status_led_pin).expect("status_led should initialize");
    #[cfg(not(feature = "one-board"))]
    status_led
        .set_low()
        .expect("driving status led should work");

    // Mount /oasisdata partition and read config file.
    log::info!("Mounting littlefs on /oasisdata partition");
    let _mounted_littlefs = mount_data_partition().expect("Mounting data partition");
    let cfg = match read_config_file() {
        Ok(Some(cfg)) => {
            log::info!("Successfully read config file");
            cfg
        }
        Ok(None) => {
            log::info!("No config file found, writing the default one to flash memory...");
            let default = TerrariumConfig::new_with_reasonable_defaults();
            write_config_file(&default).expect("Saving config file should succeed");
            default
        }
        Err(err) => {
            // Don't overwrite the file, since it has the user's settings and
            // may be readable after a reboot or firmware update.
            log::error!("Unable to read config file, using default config: {err}");
            TerrariumConfig::new_with_reasonable_defaults()
        }
    };

    #[cfg(esp32c3)]
    let terrarium = RealTerrarium::new(
        peripherals.ledc,
        peripherals.pins.gpio0,
        peripherals.pins.gpio1,
        peripherals.pins.gpio4,
        peripherals.pins.gpio3,
        peripherals.pins.gpio10,
        peripherals.i2c0,
        peripherals.temp_sensor,
    );
    #[cfg(esp32c6)]
    let terrarium = RealTerrarium::new(
        peripherals.ledc,
        peripherals.adc1,
        peripherals.pcnt0,
        peripherals.i2c0,
        peripherals.temp_sensor,
        terrarium::real_terrarium::Pins {
            vin_sense: peripherals.pins.gpio0,
            led_temp: peripherals.pins.gpio1,
            disc_vpk: peripherals.pins.gpio2,
            disc_i: peripherals.pins.gpio3,
            #[cfg(not(feature = "one-board"))]
            pd_sda: peripherals.pins.gpio4,
            #[cfg(not(feature = "one-board"))]
            pd_scl: peripherals.pins.gpio5,
            water: peripherals.pins.gpio6,
            hv_en: peripherals.pins.gpio7,
            disc_pwm: peripherals.pins.gpio10,
            #[cfg(not(feature = "one-board"))]
            led_pwm: [peripherals.pins.gpio11.into()],
            #[cfg(feature = "one-board")]
            led_pwm: [
                peripherals.pins.gpio11.into(),
                peripherals.pins.gpio4.into(),
                peripherals.pins.gpio5.into(),
                peripherals.pins.gpio15.into(),
                peripherals.pins.gpio17.into(),
            ],
            fan_en: peripherals.pins.gpio18,
            fan_pwm: peripherals.pins.gpio19,
            fan_tach: peripherals.pins.gpio20,
            sda: peripherals.pins.gpio22,
            scl: peripherals.pins.gpio23,
        },
    );
    let terrarium = terrarium.unwrap_or_else(|err| panic!("Failed to initialize terrarium: {err}"));

    let sys_loop = EspSystemEventLoop::take().expect("EspSystemEventLoop should initialize");
    let timer_service = EspTaskTimerService::new().expect("EspTaskTimerService should initialize");
    // note: the nvs partition is used to store wifi calibration data
    let nvs = EspDefaultNvsPartition::take().expect("EspDefaultNvsPartition should initialize");
    let wifi = AsyncWifi::wrap(
        EspWifi::new(peripherals.modem, sys_loop.clone(), Some(nvs))
            .expect("EspWifi should initialize"),
        sys_loop,
        timer_service,
    )
    .expect("AsyncWifi should initialize");

    let hostname = cfg.hostname().to_string();
    let cfg_wifi_details = cfg.wifi.clone();

    let controller = Arc::new(Mutex::new(TerrariumController::new(
        Arc::new(Mutex::new(terrarium)),
        cfg,
    )));

    // Initialize mdns service to broadcast the terrarium's hostname on the network.
    let mut mdns = mdns::EspMdns::take().expect("EspMdns service should initialize");
    mdns.set_hostname(&hostname)
        .expect("Setting mdns hostname should succeed");
    mdns.add_service(
        /*instance_name*/ None,
        /*service_type*/
        "_oasis_terrarium",
        /*proto*/
        "_tcp",
        /*port*/ 80,
        /*txt*/ &[],
    )
    .expect("mdns service registration should succeed");
    // The POST /config handler needs mutable access.
    let mdns = Mutex::new(mdns);
    log::info!("Setup mdns broadcast for '{}'", hostname);

    // Initialize SNTP service to determine current time from the ntp servers on
    // the internet.
    let _sntp = sntp::EspSntp::new_default().expect("SNTP Service should initialize");
    log::info!("SNTP initialized");

    // Setup http server
    let server_configuration = esp_idf_svc::http::server::Configuration {
        stack_size: HTTP_SERVER_STACK_SIZE,
        ..Default::default()
    };
    let mut http_server =
        EspHttpServer::new(&server_configuration).expect("Http server should initialize");

    // The "/" route returns the main html ui page
    http_server
        .fn_handler("/", Method::Get, |req| {
            req.into_ok_response()?
                .write_all(INDEX_HTML.as_bytes())
                .map(|_| ())
        })
        .expect("Http handler registration should succeed");

    // The "/control" route accepts POST requests that specify values to set the
    // lights, fan, and mister to.
    let ctlref1 = controller.clone();
    http_server
        .fn_handler::<anyhow::Error, _>("/control", Method::Post, move |mut req| {
            let result = read_json(&mut req).and_then(|cmd: ActuatorOverrideSet| {
                ctlref1
                    .lock()
                    .unwrap()
                    .handle_control_cmd(&cmd)
                    .map_err(|err| HttpError::new(400, err))
            });
            send_result(req, result)
        })
        .expect("Http handler registration should succeed");

    // The "/state" route returns the current actuator settings and sensor
    // readings.
    let ctlref2 = controller.clone();
    http_server
        .fn_handler::<anyhow::Error, _>("/state", Method::Get, move |req| {
            let terrarium = ctlref2.lock().unwrap().terrarium();
            let state = get_terrarium_state(&mut *terrarium.lock().unwrap());
            send_json(req, &state)
        })
        .expect("Http handler registration should succeed");

    // GET "/config" returns the terrarium configuration
    let ctlref3 = controller.clone();
    http_server
        .fn_handler::<anyhow::Error, _>("/config", Method::Get, move |req| {
            let config = ctlref3.lock().unwrap().config().clone();
            send_json(req, &config)
        })
        .expect("Http handler registration should succeed");

    // POST "/config" updates the terrarium configuration
    let ctlref4 = controller.clone();
    http_server
        .fn_handler::<anyhow::Error, _>("/config", Method::Post, move |mut req| {
            log::info!("got POST /config");
            let result =
                read_json(&mut req).and_then(|update| update_config(&ctlref4, &mdns, &update));
            send_result(req, result)
        })
        .expect("Http handler registration should succeed");

    print_terrarium_info(&mut *controller.lock().unwrap().terrarium().lock().unwrap());

    // lightning test
    if false {
        controller
            .lock()
            .unwrap()
            .terrarium()
            .lock()
            .unwrap()
            .set_lights(1.0);
        spawner.must_spawn(effects::lightning(controller.lock().unwrap().terrarium()));
    }

    spawner.must_spawn(terrarium_controller_main_loop(controller.clone()));
    let influx_ctlr = controller.clone();
    std::thread::Builder::new()
        .name("influxdb".into())
        .stack_size(INFLUXDB_THREAD_STACK_SIZE)
        .spawn(move || record_to_influxdb_forever(influx_ctlr))
        .expect("Spawning influxdb thread should succeed");
    spawner.must_spawn(reset_button_watcher(
        peripherals.pins.gpio9,
        controller.clone(),
        spawner,
    ));
    spawner.must_spawn(wifi_management_task(wifi));
    #[cfg(feature = "one-board")]
    spawner.must_spawn(show_status(
        RgbLed::new(peripherals.rmt.channel0, peripherals.pins.gpio21)
            .expect("status led should initialize"),
        controller.lock().unwrap().terrarium(),
    ));

    // send initial wifi info based on the config file.
    WIFI_DETAILS_SIGNAL.signal(cfg_wifi_details);

    // wait forever
    loop {
        Timer::after(Duration::from_secs(100000)).await;
    }
}

// An error to send back as the response to an http request.
struct HttpError {
    status: u16,
    message: String,
}

impl HttpError {
    fn new(status: u16, message: impl std::fmt::Display) -> Self {
        Self {
            status,
            message: message.to_string(),
        }
    }
}

type HttpRequest<'a, 'r> = Request<&'a mut EspHttpServerConnection<'r>>;

fn read_json<T: DeserializeOwned>(req: &mut HttpRequest) -> Result<T, HttpError> {
    let len = req.content_len().unwrap_or(0) as usize;
    if len > MAX_REQUEST_LEN {
        return Err(HttpError::new(413, "Request too big"));
    }

    let mut buf = vec![0; len];
    req.read_exact(&mut buf)
        .map_err(|err| HttpError::new(400, format!("error reading request: {err:?}")))?;
    serde_json::from_slice(&buf)
        .map_err(|err| HttpError::new(400, format!("json parse error: '{err}'")))
}

fn send_json<T: Serialize>(req: HttpRequest, value: &T) -> anyhow::Result<()> {
    let body = serde_json::to_vec(value)?;
    req.into_ok_response()?.write_all(&body)?;
    Ok(())
}

// Sends an empty response on success, or the error's status and message.
fn send_result(req: HttpRequest, result: Result<(), HttpError>) -> anyhow::Result<()> {
    if let Err(err) = result {
        log::error!("Http request failed ({}): {}", err.status, err.message);
        req.into_status_response(err.status)?
            .write_all(err.message.as_bytes())?;
    }
    Ok(())
}

// Applies a config update, saves it, and makes any wifi or hostname changes
// take effect.
fn update_config(
    controller: &Mutex<TerrariumController>,
    mdns: &Mutex<mdns::EspMdns>,
    update: &TerrariumConfigUpdate,
) -> Result<(), HttpError> {
    // Release the lock before writing to flash, which can be slow, so that it
    // doesn't hold up the controller loop.
    let config = {
        let mut controller = controller.lock().unwrap();
        controller
            .update_config(update)
            .map_err(|err| HttpError::new(400, format!("config update rejected: {err}")))?;
        controller.config().clone()
    };
    write_config_file(&config)
        .map_err(|err| HttpError::new(500, format!("error saving config: {err}")))?;
    log::info!("Successfully updated config via /config http");

    if update.name != Update::NoChange {
        let hostname = config.hostname();
        match mdns.lock().unwrap().set_hostname(hostname) {
            Ok(()) => log::info!("Successfully updated mdns hostname to '{hostname}'"),
            Err(err) => log::error!("Error setting mdns hostname to '{hostname}': {err}"),
        }
    }
    if update.wifi != Update::NoChange {
        WIFI_DETAILS_SIGNAL.signal(config.wifi);
    }
    Ok(())
}

#[embassy_executor::task]
async fn reset_button_watcher(
    pin: gpio::Gpio9,
    controller: Arc<Mutex<TerrariumController>>,
    spawner: Spawner,
) {
    // button pulls low via 10k R when pressed
    // Some of this code comes from:
    // https://github.com/esp-rs/std-training/blob/5831eba5c7735400580a2e35116b87834f714a13/advanced/button-interrupt/examples/solution.rs
    let mut rst_button = gpio::PinDriver::input(pin).expect("reset pin");
    rst_button.set_pull(gpio::Pull::Up).expect("reset pin");

    loop {
        rst_button.wait_for_falling_edge().await.unwrap();
        println!("Reset button pressed!");

        // Start breathing leds to indicate that the reset button press was/is registered.
        controller.lock().unwrap().takeover_lights();
        let breathe_ctx = Arc::new(CancelContext::new());
        spawner.must_spawn(effects::breathe(
            controller.lock().unwrap().terrarium(),
            0.05,
            0.5,
            1_000,
            breathe_ctx.clone(),
        ));

        // Wait until either 5 seconds has elapsed (then do a reset) or the
        // button is released early (reset is cancelled).
        let result = select::select(
            rst_button.wait_for_rising_edge(),
            Timer::after(Duration::from_secs(5)),
        )
        .await;
        breathe_ctx.cancel_and_wait().await;
        controller.lock().unwrap().release_lights();

        match result {
            select::Either::First(_) => {
                log::info!("Rst button was released early, not resetting");
            }
            select::Either::Second(_) => {
                log::info!("Rst button was held down for 5s, resetting...");

                // do a second "breathe" effect, but blink much faster to
                // indicate that reset was registered.
                let breathe_ctx2 = Arc::new(CancelContext::new());
                spawner.must_spawn(effects::breathe(
                    controller.lock().unwrap().terrarium(),
                    0.05,
                    0.5,
                    100,
                    breathe_ctx2.clone(),
                ));
                Timer::after(Duration::from_secs(1)).await;
                breathe_ctx2.cancel_and_wait().await;

                // Delete config file and reboot.
                if let Err(err) = delete_config_file() {
                    log::error!("Error deleting config file: {err}");
                }
                log::error!("Restarting esp32");
                esp_idf_hal::reset::restart();
            }
        }
    }
}

// If the given wifi_details is Some, connect to the specified network. If
// network connection fails or if no network is specified, setup an access
// point named something like "oasis-xxxx" that the user can connect to.
async fn try_connect_wifi_with_ap_fallback(
    wifi: &mut AsyncWifi<EspWifi<'static>>,
    wifi_details_opt: &Option<WifiDetails>,
) {
    // Try to connect to network if specified
    if let Some(wifi_details) = &wifi_details_opt {
        log::info!("Connecting to wifi using creds from config...");
        if let Err(connect_err) = connect_wifi(wifi, &wifi_details).await {
            log::error!(
                "Error connecting to wifi network '{}': {}",
                wifi_details.ssid,
                connect_err
            );
        } else {
            // Success! We're on the network.
            log::info!("Connected to wifi network '{}'", wifi_details.ssid);
            match wifi.wifi().sta_netif().get_ip_info() {
                Ok(ip_info) => {
                    log::info!("Terrarium is live at ip address: {}", ip_info.ip)
                }
                Err(err) => log::error!("Error getting ip address: {}", err),
            }
            return;
        }
    }

    // If no network was specified or we failed to connect,
    // setup/broadcast our own access point.
    log::error!("Setting up access point...");
    if let Err(err) = setup_wifi_ap(wifi).await {
        log::error!("Error setting up access point: {}", err);
        // TODO: what do we do here? setting up an access point shouldn't fail -
        // it doesn't have any dependencies external to the device. do we
        // reboot? what if we get stuck in a reboot loop?
    } else {
        log::info!("Access point setup");
    }
}

// Wait for a signal that passes WifiDetails on each change. Setup an
// access point or network connection based on them. If connect fails, setup an
// access point, then periodically retry the connection to the specified
// network in case it comes back online. As a last resort, restart the esp32 if
// we have credentials but haven't had a working connection for a long time.
#[embassy_executor::task]
async fn wifi_management_task(mut wifi: AsyncWifi<EspWifi<'static>>) {
    let mut latest_wifi_setup_time = Instant::now();
    let mut latest_wifi_details: Option<WifiDetails> = None;
    // Last time the station connection was verified to be up (associated and
    // has an ip address).
    let mut latest_sta_ok_time = Instant::now();

    loop {
        match select::select(
            WIFI_DETAILS_SIGNAL.wait(),
            Timer::after(Duration::from_secs(61)),
        )
        .await
        {
            select::Either::First(wifi_details_opt) => {
                log::info!(
                    "wifi_management_task got new wifi details: {:?}",
                    wifi_details_opt
                );
                // The web ui sends the wifi details along with the hostname, so
                // they often haven't changed.
                let is_up = match wifi_details_opt {
                    Some(_) => sta_connection_ok(&wifi),
                    None => ap_started(&wifi),
                };
                if is_up && wifi_details_opt == latest_wifi_details {
                    log::info!("Wifi details didn't change, nothing to do");
                    continue;
                }
                latest_wifi_details = wifi_details_opt;

                // WifiDetails typically come from an http handler. If we
                // immediately reconfigure wifi, the http handler won't be able
                // to send a response. Wait a short period to allow the handler
                // to finish, then re-configure wifi.
                Timer::after(Duration::from_millis(10)).await;

                try_connect_wifi_with_ap_fallback(&mut wifi, &latest_wifi_details).await;
                latest_wifi_setup_time = Instant::now();
                latest_sta_ok_time = Instant::now();
            }
            select::Either::Second(_) => {
                if latest_wifi_details.is_some() {
                    // "ap mode" means the terrarium is hosting/broadcasting
                    //  it's own wifi network. It does this temporarily if we
                    //  have credentials to connect to another network, but we
                    //  failed to connect.
                    let in_temporary_ap_mode = ap_started(&wifi);
                    if in_temporary_ap_mode {
                        let timeout_elapsed = (Instant::now() - latest_wifi_setup_time)
                            > std::time::Duration::from_secs(5 * 60);
                        if timeout_elapsed {
                            try_connect_wifi_with_ap_fallback(&mut wifi, &latest_wifi_details)
                                .await;
                            latest_wifi_setup_time = Instant::now();
                        }
                    } else if !sta_connection_ok(&wifi) {
                        // wifi connection got dropped or lost its ip address, try again
                        log::warn!("Wifi connection is down, reconnecting...");
                        try_connect_wifi_with_ap_fallback(&mut wifi, &latest_wifi_details).await;
                        latest_wifi_setup_time = Instant::now();
                    }

                    if sta_connection_ok(&wifi) {
                        latest_sta_ok_time = Instant::now();
                    } else if (Instant::now() - latest_sta_ok_time) > MAX_WIFI_DOWN_DURATION {
                        log::error!(
                            "No working wifi connection for {:?}, restarting esp32",
                            MAX_WIFI_DOWN_DURATION
                        );
                        esp_idf_hal::reset::restart();
                    }
                }
            }
        };
        *WIFI_STATUS.lock().unwrap() = wifi_status(&wifi);
    }
}

fn wifi_status(wifi: &AsyncWifi<EspWifi<'static>>) -> WifiStatus {
    if ap_started(wifi) {
        WifiStatus::Setup
    } else if sta_connection_ok(wifi) {
        WifiStatus::Connected
    } else {
        WifiStatus::Connecting
    }
}

// Shows the terrarium's status with the light in the lid. See status_light.rs for
// what the colors mean.
#[cfg(feature = "one-board")]
#[embassy_executor::task]
async fn show_status(
    mut led: RgbLed<'static>,
    terrarium: Arc<Mutex<dyn terralib::terrarium::Terrarium>>,
) {
    use terralib::status_light::{status_color, WHITE};
    if let Err(err) = led.set(WHITE) {
        log::error!("Error setting status led: {err}");
    }
    // The power supply and sensors take a few seconds to check
    Timer::after(Duration::from_secs(3)).await;
    loop {
        let hardware = terrarium.lock().unwrap().hardware_status();
        if let Some(hardware) = hardware {
            let color = status_color(&hardware, *WIFI_STATUS.lock().unwrap());
            // Set even if it hasn't changed, in case the light was unplugged.
            if let Err(err) = led.set(color) {
                log::error!("Error setting status led: {err}");
            }
        }
        Timer::after(Duration::from_secs(1)).await;
    }
}

// Returns true if we're hosting our own wifi network.
fn ap_started(wifi: &AsyncWifi<EspWifi<'static>>) -> bool {
    wifi.wifi().driver().is_ap_started().unwrap_or_else(|err| {
        log::error!("Error querying wifi mode: {}", err);
        false
    })
}

// Returns true if we're connected to a wifi network and have an ip address.
fn sta_connection_ok(wifi: &AsyncWifi<EspWifi<'static>>) -> bool {
    let connected = wifi.is_connected().unwrap_or_else(|err| {
        log::error!("Error getting wifi connection status: {}", err);
        false
    });
    let netif_up = wifi.wifi().sta_netif().is_up().unwrap_or_else(|err| {
        log::error!("Error getting wifi netif status: {}", err);
        false
    });
    connected && netif_up
}

// Create our own wifi network named "oasis-xxxx" (where xxxx is a random 4-digit number)
async fn setup_wifi_ap(wifi: &mut AsyncWifi<EspWifi<'static>>) -> anyhow::Result<()> {
    if wifi.is_started()? {
        log::error!("Stopping wifi...");
        wifi.stop().await?;
    }

    // Generate an access point ssid with a random 4-digit suffix
    let mut rng = rand::rng();
    let suffix = rng.random_range(1000..=9999);
    let mut ap_ssid: heapless::String<32> = heapless::String::new();
    std::fmt::write(&mut ap_ssid, format_args!("oasis-{suffix}")).expect("");

    let wifi_configuration = wifi::Configuration::AccessPoint(wifi::AccessPointConfiguration {
        ssid: ap_ssid.clone(),
        password: "".try_into().unwrap(),
        auth_method: wifi::AuthMethod::None,
        ..Default::default()
    });

    wifi.set_configuration(&wifi_configuration)?;
    wifi.start().await?;

    log::info!("WiFi AP '{ap_ssid}' started successfully!");

    Ok(())
}

// Connect to the wifi network
async fn connect_wifi(
    wifi: &mut AsyncWifi<EspWifi<'static>>,
    creds: &WifiDetails,
) -> anyhow::Result<()> {
    if wifi.is_started()? {
        log::error!("Stopping wifi...");
        wifi.stop().await?;
    }

    let wifi_configuration: wifi::Configuration =
        wifi::Configuration::Client(wifi::ClientConfiguration {
            // Return an error rather than panicking on bad creds (e.g. from
            // an old config file) so that we fall back to AP mode instead of
            // boot looping.
            ssid: creds
                .ssid
                .as_str()
                .try_into()
                .map_err(|_| anyhow::anyhow!("wifi ssid too long"))?,
            bssid: None,
            auth_method: wifi::AuthMethod::WPA2Personal,
            password: creds
                .password
                .as_str()
                .try_into()
                .map_err(|_| anyhow::anyhow!("wifi password too long"))?,
            channel: None,
            ..Default::default()
        });

    wifi.set_configuration(&wifi_configuration)?;
    wifi.start().await?;
    // Power saving makes mdns and incoming connections unreliable.
    esp_idf_svc::sys::esp!(unsafe {
        esp_idf_svc::sys::esp_wifi_set_ps(esp_idf_svc::sys::wifi_ps_type_t_WIFI_PS_NONE)
    })?;
    wifi.connect().await?;
    wifi.wait_netif_up().await?;

    Ok(())
}

fn mount_data_partition() -> anyhow::Result<MountedLittlefs<Littlefs<u8>>> {
    let mut littlefs: Littlefs<u8> = unsafe { Littlefs::new_partition("oasisdata")? };
    let mounted_littlefs = match MountedLittlefs::mount(littlefs, "/oasisdata") {
        Ok(lfs) => lfs,
        Err(err) => {
            log::warn!("Failed to mount littlefs with error: {err}");
            log::warn!(
                "Assuming (blindly) that mount failure was due to lack of littlefs formatting. trying a format"
            );
            log::warn!("Formatting the littlefs partition");
            littlefs = unsafe { Littlefs::new_partition("oasisdata")? };
            littlefs.format()?;
            log::warn!("littlefs partition formatted. attempting to mount again");
            MountedLittlefs::mount(littlefs, "/oasisdata")?
        }
    };
    log::info!("Filesystem usage: {:?}", mounted_littlefs.info()?);
    Ok(mounted_littlefs)
}

// Returns None if there is no config file.
fn read_config_file() -> anyhow::Result<Option<TerrariumConfig>> {
    let file = match File::open(CONFIG_FILE_PATH) {
        Ok(file) => file,
        Err(err) if err.kind() == std::io::ErrorKind::NotFound => return Ok(None),
        Err(err) => return Err(err.into()),
    };
    Ok(Some(serde_json::from_reader(file)?))
}

fn delete_config_file() -> anyhow::Result<()> {
    Ok(std::fs::remove_file(CONFIG_FILE_PATH)?)
}

fn write_config_file(cfg: &TerrariumConfig) -> anyhow::Result<()> {
    // Write to a temp file, then rename, so that losing power partway through
    // doesn't lose the existing config.
    let mut file = File::create(CONFIG_TEMP_FILE_PATH)?;
    serde_json::to_writer(&mut file, cfg)?;
    file.sync_all()?;
    drop(file);
    std::fs::rename(CONFIG_TEMP_FILE_PATH, CONFIG_FILE_PATH)?;
    Ok(())
}

// Temperature conversion.
fn c_to_f(c: f32) -> f32 {
    c * 1.8 + 32.0
}

// Records the current terrarium state to influxdb. Useful for tracking
// humidity+temperature, etc. over time and drawing pretty graphs.
fn record_to_influxdb(
    client: &mut HttpClient<EspHttpConnection>,
    config: &influxdb::Config,
    state: &TerrariumState,
) -> anyhow::Result<()> {
    let mist = if state.actuators.mist { 1.0 } else { 0.0 };
    let fan = if state.actuators.fans { 1.0 } else { 0.0 };
    let sens_vals = if let Some(sens_vals) = state.sensors {
        sens_vals
    } else {
        SensorValues {
            humid: -1.0,
            temp: -1.0,
        }
    };
    let cpu_temp_f = if let Some(cpu_temp) = state.cpu_temp {
        c_to_f(cpu_temp)
    } else {
        -1.0
    };
    let payload = std::format!(
        "mydata sht30.temperature_c={},sht30.temperature_f={},sht30.humidity={},led.value={},mist.value={},fan.value={},cpu_temp_f.value={}",
        sens_vals.temp,
        c_to_f(sens_vals.temp),
        sens_vals.humid * 100.0,
        state.actuators.lights,
        mist,
        fan,
        cpu_temp_f,
    );

    // Prepare headers and URL
    let auth = std::format!("Token {}", config.token);
    let headers = [
        ("Authorization", auth.as_str()),
        ("Accept", "application/json"),
    ];
    let url = std::format!(
        "{}/api/v2/write?bucket={}&org={}",
        config.address,
        config.bucket,
        config.org,
    );

    // Send request
    let mut request = client.post(&url, &headers)?;
    request.write_all(payload.as_bytes())?;
    request.flush()?;
    let mut response = request.submit()?;

    // Process response
    let status = response.status();
    if status < 200 || status > 300 {
        let mut buf = [0u8; 1024];
        let bytes_read = io::try_read_full(&mut response, &mut buf).map_err(|e| e.0)?;
        return Err(match std::str::from_utf8(&buf[0..bytes_read]) {
            Ok(body_string) => {
                anyhow::anyhow!(
                    "Error from influxdb (truncated to {} bytes): {:?}",
                    buf.len(),
                    body_string
                )
            }
            Err(e) => anyhow::anyhow!("Error decoding response body from influxdb: {e}"),
        });
    }

    Ok(())
}

// Records the terrarium's state to influx db every 10 seconds. Runs on its own
// thread because the http requests are blocking and would otherwise stall the
// async executor (controller loop, wifi management, etc).
fn record_to_influxdb_forever(controller: Arc<Mutex<TerrariumController>>) {
    loop {
        std::thread::sleep(std::time::Duration::from_secs(10));

        // Copy config and state, then release the locks before making the
        // (potentially slow) http request.
        let (config, state) = {
            let ctlr = controller.lock().unwrap();
            let Some(config) = ctlr.config().influxdb.clone() else {
                continue;
            };
            let terrarium = ctlr.terrarium();
            let state = get_terrarium_state(&mut *terrarium.lock().unwrap());
            (config, state)
        };

        let conn = match EspHttpConnection::new(&esp_idf_svc::http::client::Configuration {
            timeout: Some(INFLUXDB_TIMEOUT),
            ..Default::default()
        }) {
            Ok(conn) => conn,
            Err(err) => {
                log::error!("Error creating influxdb http connection: {err}");
                continue;
            }
        };
        let mut client = HttpClient::wrap(conn);
        if let Err(err) = record_to_influxdb(&mut client, &config, &state) {
            log::error!("Error recording to influxdb: {err}");
        }
    }
}
