// The sht30 temperature+humidity sensor and the esp32's internal temperature
// sensor. Both board versions have these.

use esp_idf_hal::delay::{Delay, TickType};
use esp_idf_hal::gpio::{InputPin, OutputPin};
use esp_idf_hal::i2c::*;
use esp_idf_hal::peripheral::Peripheral;
use esp_idf_hal::sys::EspError;
use esp_idf_hal::temp_sensor::{TempSensor, TempSensorConfig, TempSensorDriver};
use esp_idf_hal::units::*;
use sht3x::{Address, ClockStretch, Repeatability, Sht3x};
use std::time::Duration;
use terralib::types::SensorValues;

// Max time to wait for a single i2c transfer. esp-idf-hal's embedded-hal impls
// wait forever, which hangs the caller (and anything waiting on its locks) if
// the bus gets stuck.
const I2C_TIMEOUT: TickType = TickType::new_millis(100);

// Wraps I2cDriver so that each transfer uses I2C_TIMEOUT instead of blocking
// forever.
struct TimeoutI2c<'a>(I2cDriver<'a>);

impl embedded_hal_0_2::blocking::i2c::Read for TimeoutI2c<'_> {
    type Error = EspError;

    fn read(&mut self, address: u8, buffer: &mut [u8]) -> Result<(), Self::Error> {
        self.0.read(address, buffer, I2C_TIMEOUT.ticks())
    }
}

impl embedded_hal_0_2::blocking::i2c::Write for TimeoutI2c<'_> {
    type Error = EspError;

    fn write(&mut self, address: u8, bytes: &[u8]) -> Result<(), Self::Error> {
        self.0.write(address, bytes, I2C_TIMEOUT.ticks())
    }
}

impl embedded_hal_0_2::blocking::i2c::WriteRead for TimeoutI2c<'_> {
    type Error = EspError;

    fn write_read(
        &mut self,
        address: u8,
        bytes: &[u8],
        buffer: &mut [u8],
    ) -> Result<(), Self::Error> {
        self.0
            .write_read(address, bytes, buffer, I2C_TIMEOUT.ticks())
    }
}

pub struct Sensors<'a> {
    sht30: Sht3x<TimeoutI2c<'a>>,
    // esp32 on-board temperature sensor.
    temp_sensor_driver: Option<TempSensorDriver<'a>>,
}

impl<'a> Sensors<'a> {
    pub fn new(
        i2c: I2C0,
        sda: impl Peripheral<P = impl InputPin + OutputPin> + 'a,
        scl: impl Peripheral<P = impl InputPin + OutputPin> + 'a,
        temp_sensor: TempSensor,
    ) -> Result<Self, EspError> {
        // setup temp/humidity sensor
        let config = I2cConfig::new()
            .baudrate(400.kHz().into())
            .timeout(Duration::from_millis(1).into());
        let i2c = I2cDriver::new(i2c, sda, scl, &config)?;
        let mut sht30 = Sht3x::new(TimeoutI2c(i2c), Address::Low);
        match sht30.status(&mut Delay::new(100)) {
            Ok(status) => log::info!("sht30 status raw: {status:?}"),
            Err(err) => log::error!("Error getting sht30 status: {:?}", err),
        };

        // Setup esp32 internal temp sensor.
        let temp_sens_cfg = TempSensorConfig::default();
        let temp_sensor_driver = match TempSensorDriver::new(&temp_sens_cfg, temp_sensor) {
            Ok(mut drv) => match drv.enable() {
                Ok(()) => Some(drv),
                Err(err) => {
                    log::error!("Failed to enable esp32 internal temp sensor: {err}");
                    None
                }
            },
            Err(err) => {
                log::error!("Failed to setup esp32 internal temp sensor: {err}");
                None
            }
        };

        Ok(Self {
            sht30,
            temp_sensor_driver,
        })
    }

    pub fn read_sensors(&mut self) -> Option<SensorValues> {
        let m_result = self.sht30.measure(
            ClockStretch::Enabled,
            Repeatability::High,
            &mut Delay::new(0),
        );
        match m_result {
            // note: the sht3x library returns integer measurements 100x the
            // actual values, so we divide by 100 to get actual degrees celsius
            // and relative humidity %.
            Ok(m) => Some(SensorValues {
                temp: (m.temperature as f32) / 100.0,
                humid: (m.humidity as f32) / 100.0 / 100.0,
            }),
            Err(err) => {
                log::error!("Error reading sht30 sensor {:?}", err);
                None
            }
        }
    }

    pub fn read_cpu_temp(&mut self) -> Option<f32> {
        // esp32 internal temp sensor
        if let Some(sens) = &mut self.temp_sensor_driver {
            match sens.get_celsius() {
                Ok(t) => Some(t),
                Err(err) => {
                    log::error!("Error reading esp32 internal temperature: {}", err);
                    None
                }
            }
        } else {
            log::error!(
                "Esp32 internal temp sensor driver not installed. Something must have failed at startup."
            );
            None
        }
    }
}
