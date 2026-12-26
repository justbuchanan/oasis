pub mod effects;
pub mod mist;
mod sensors;

// The board is chosen by the chip that this is built for: version 1 boards have
// an esp32-c3 and version 2 boards have an esp32-c6.
#[cfg_attr(esp32c3, path = "real_terrarium.rs")]
#[cfg_attr(esp32c6, path = "real_terrarium_v2.rs")]
pub mod real_terrarium;
