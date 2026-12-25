"""Shared dimensions for the v2 design.

z=0 is the top edge of the glass and +z is up. The fan is on the +x side and the
mainboard is on the -y side (the back). Lengths are in mm, angles in degrees.
"""

import dimensions as v1

# Glass cylinder vase, 8" x 12" nominal
# ------------------------------------------------------------------------------
# NOTE: these are hand-blown. Measure the real one, then update these values.
# Only the Collar and Base depend on them.
glass_outer_r = 100
glass_wall_th = 4.75
glass_inner_r = glass_outer_r - glass_wall_th
glass_h = 300
glass_floor_th = 10
# the biggest that an "8 inch" vase should be
glass_max_outer_r = 4 * v1.INCH

# Cover
# ------------------------------------------------------------------------------
cover_r = 103
cover_top_z = 50
cover_bottom_z = 1
cover_plate_th = 3
# opening that the Tray fits into from below
cover_bore_r = 94.5
assert cover_r < 104, "Too big to print on a prusa i3"

# Gasket between the glass and the Cover. It also covers the seam between the
# Cover and the Tray.
gasket_inner_r = 93
gasket_outer_r = 101
gasket_th = 1

# Tray
# ------------------------------------------------------------------------------
tray_bottom_z = -10
tray_floor_th = 2
tray_floor_z = tray_bottom_z + tray_floor_th
tray_r = 91.5
tray_wall_th = 2.2

# leds are placed symmetrically around the fan duct
led_angles = [(i + 0.5) * 360 / v1.led_count for i in range(v1.led_count)]
# The LED board fits in five ways. This one puts its connector closest to the
# mainboard's.
ledboard_rotation_angle = led_angles[3]

# Mainboard. Its curved edge is centered on the lid, and it has a notch that fits
# around the well.
# ------------------------------------------------------------------------------
# bottom of the pcb. Cables plug in from below, above the LED board.
mainboard_z = 29
mainboard_w = 96
mainboard_back_y = -(v1.mainboard_arc_r - v1.mainboard_arc_to_back_dist)
mainboard_hole_y = mainboard_back_y - v1.mainboard_hole_offset
mainboard_button_y = mainboard_back_y - v1.mainboard_button_offset
usb_angle = 270 + v1.mainboard_usb_port_angle_deg
# side of the well that the mister's wires come out of, next to their connector
mister_wire_angle = 225

# Four long screws go through the Collar and Tray and into the Cover
stack_screw_r = 85.5
stack_screw_angles = (48, 132, 213, 327)
# where the Tray's screw posts meet the Cover's
stack_joint_z = 6

# Well that the Tank drops into. It narrows to pass through the ledboard.
# ------------------------------------------------------------------------------
well_th = 1.8
well_lower_r = v1.ledboard_inner_r - 1
well_upper_r = 52.2
well_cone_z = 6.5
# the top flares out to catch water that's spilled while filling the tank
well_top_z = cover_top_z - 7.4
well_flare = 3.6
well_hole_r = 36

# Tank and mister
# ------------------------------------------------------------------------------
tank_gap = 0.6
# Six perimeters with a 0.4mm nozzle, so there's no infill for water to seep through
tank_wall_th = 2.5
tank_floor_th = 2.4
tank_top_z = cover_top_z - 3.4
# highest possible water level: overflow slots let anything above this drain out
water_z = cover_top_z - 20
# recommended water level, about 75% full. This leaves room for tilting the terrarium.
fill_z = 23.3
# surface that the mister's lower o-ring sits in
mister_seat_z = cover_top_z - 13.5
# top surface of the mister disc, which has to stay above the water
mister_disc_z = mister_seat_z + 1.5
assert mister_disc_z - water_z >= 7, "The mister must stay above the water"

# Fan and its duct
# ------------------------------------------------------------------------------
fan_x = 72.6
fan_z = 22
# slot in the Tray's floor that air blows through
duct_x = (73, 87)
duct_w = 40
duct_th = 1.6

# Collar
# ------------------------------------------------------------------------------
# The lid rests on this when it's set down, so it's the lowest point.
collar_bottom_z = -24
collar_r = 90.5

# Humidity sensor
# ------------------------------------------------------------------------------
sensor_r = 80.5
sensor_angle = 165

# Humid air leaves through notches in the Cover, opposite of the fan
exhaust_angles = [180 + a for a in (-24, -12, 0, 12, 24)]
