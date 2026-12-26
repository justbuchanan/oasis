// A pwm output that uses the motor control (mcpwm) peripheral. One-board
// terrariums use it for the fan, because the 5 LEDs and the mister use all 6 of
// the esp32-c6's ledc channels. esp-idf-hal doesn't have a driver for it.

use esp_idf_hal::gpio::{AnyOutputPin, Pin};
use esp_idf_hal::sys::*;

const RESOLUTION_HZ: u32 = 10_000_000;

pub struct McpwmOutput {
    // This is never freed, since the terrarium lasts until the esp32 restarts.
    generator: mcpwm_gen_handle_t,
    comparator: mcpwm_cmpr_handle_t,
    period_ticks: u32,
    _pin: AnyOutputPin,
}

// The mcpwm functions can be called from any thread.
unsafe impl Send for McpwmOutput {}

impl McpwmOutput {
    // The pin is low until set_duty() is called.
    pub fn new(pin: AnyOutputPin, frequency_hz: u32) -> Result<Self, EspError> {
        let period_ticks = RESOLUTION_HZ / frequency_hz;
        let timer_config = mcpwm_timer_config_t {
            clk_src: soc_periph_mcpwm_timer_clk_src_t_MCPWM_TIMER_CLK_SRC_DEFAULT,
            resolution_hz: RESOLUTION_HZ,
            count_mode: mcpwm_timer_count_mode_t_MCPWM_TIMER_COUNT_MODE_UP,
            period_ticks,
            ..Default::default()
        };
        let operator_config = mcpwm_operator_config_t::default();
        // Changes the duty in between periods
        let mut comparator_config = mcpwm_comparator_config_t::default();
        comparator_config.flags.set_update_cmp_on_tez(1);
        let generator_config = mcpwm_generator_config_t {
            gen_gpio_num: pin.pin(),
            ..Default::default()
        };

        let mut timer = std::ptr::null_mut();
        let mut operator = std::ptr::null_mut();
        let mut comparator = std::ptr::null_mut();
        let mut generator = std::ptr::null_mut();
        unsafe {
            esp!(mcpwm_new_timer(&timer_config, &mut timer))?;
            esp!(mcpwm_new_operator(&operator_config, &mut operator))?;
            esp!(mcpwm_operator_connect_timer(operator, timer))?;
            esp!(mcpwm_new_comparator(
                operator,
                &comparator_config,
                &mut comparator
            ))?;
            esp!(mcpwm_new_generator(
                operator,
                &generator_config,
                &mut generator
            ))?;
            esp!(mcpwm_generator_set_force_level(generator, 0, true))?;
            // High at the start of each period, then low once it reaches the duty.
            esp!(mcpwm_generator_set_action_on_timer_event(
                generator,
                mcpwm_gen_timer_event_action_t {
                    direction: mcpwm_timer_direction_t_MCPWM_TIMER_DIRECTION_UP,
                    event: mcpwm_timer_event_t_MCPWM_TIMER_EVENT_EMPTY,
                    action: mcpwm_generator_action_t_MCPWM_GEN_ACTION_HIGH,
                }
            ))?;
            esp!(mcpwm_generator_set_action_on_compare_event(
                generator,
                mcpwm_gen_compare_event_action_t {
                    direction: mcpwm_timer_direction_t_MCPWM_TIMER_DIRECTION_UP,
                    comparator,
                    action: mcpwm_generator_action_t_MCPWM_GEN_ACTION_LOW,
                }
            ))?;
            esp!(mcpwm_timer_enable(timer))?;
            esp!(mcpwm_timer_start_stop(
                timer,
                mcpwm_timer_start_stop_cmd_t_MCPWM_TIMER_START_NO_STOP
            ))?;
        }
        Ok(Self {
            generator,
            comparator,
            period_ticks,
            _pin: pin,
        })
    }

    // @duty is from 0 to 1.
    pub fn set_duty(&mut self, duty: f32) -> Result<(), EspError> {
        let ticks = (duty * self.period_ticks as f32).round() as u32;
        // The timer never reaches period_ticks, so fully on and off are forced.
        let force_level = if ticks == 0 {
            0
        } else if ticks >= self.period_ticks {
            1
        } else {
            esp!(unsafe { mcpwm_comparator_set_compare_value(self.comparator, ticks) })?;
            -1 // use the pwm
        };
        esp!(unsafe { mcpwm_generator_set_force_level(self.generator, force_level, true) })
    }
}
