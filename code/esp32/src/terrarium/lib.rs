pub mod effects;
#[cfg(feature = "one-board")]
mod mcpwm;
pub mod mist;
#[cfg(feature = "one-board")]
pub mod rgb_led;
mod sensors;

// The board is chosen by the chip that this is built for: version 1 boards have
// an esp32-c3 and version 2 boards have an esp32-c6. The one-board feature is for
// version 2 boards with the LEDs on the same board.
#[cfg(all(feature = "one-board", not(esp32c6)))]
compile_error!("the one-board feature needs MCU=esp32c6");
#[cfg_attr(esp32c3, path = "real_terrarium.rs")]
#[cfg_attr(esp32c6, path = "real_terrarium_v2.rs")]
pub mod real_terrarium;
