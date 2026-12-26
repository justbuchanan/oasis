"""Shared dimensions for the v2 design.

z=0 is the top edge of the glass and +z is up. The fan is on the +x side and the
mainboard is on the -y side (the back). Lengths are in mm, angles in degrees.
"""

import dimensions as v1

# Glass cylinder vase, 8" x 12" nominal
# ------------------------------------------------------------------------------
# NOTE: these are hand-blown, so the real one won't match. The lid works with a range
# of sizes, which are listed in the README.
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

# The Crown sits in a tapered opening in the top
crown_r = 60

# Optional adhesive foam tape between the glass and the Cover, 1/4" x 1/8". It sits
# inside of a lip, which also keeps the lid centered if there's no tape.
gasket_inner_r = 95.7
gasket_w = v1.INCH / 4
gasket_groove_depth = 1.9

# Tray
# ------------------------------------------------------------------------------
tray_bottom_z = -10
tray_floor_th = 2
tray_floor_z = tray_bottom_z + tray_floor_th
tray_r = 91.5
tray_wall_th = 2.2
# rim that the Cover sits on
tray_flange_r = cover_bore_r - 0.4
tray_flange_top_z = cover_bottom_z + 3
# Above the rim, everything on the Tray has to fit inside of this to get past the
# Cover's ledge. The fan, exhaust, and usb port are exceptions, and have gaps in the
# ledge.
tray_upper_r = 91.2

# leds are placed symmetrically around the fan duct
led_angles = [(i + 0.5) * 360 / v1.led_count for i in range(v1.led_count)]
# The LED board fits in five ways. This one puts its connector closest to the
# mainboard's.
ledboard_rotation_angle = led_angles[3]
# stick-on heatsinks on the back of the LED board, one on either side of each led
heatsink_r = 59
heatsink_angles = [a + s * 8.2 for a in led_angles for s in (-1, 1)]

# Mainboard. Its curved edge is centered on the lid, and it has a notch that fits
# around the well.
# ------------------------------------------------------------------------------
# bottom of the pcb. Cables plug in from below, above the LED board.
mainboard_z = 29
mainboard_w = 96
mainboard_back_y = -(v1.mainboard_arc_r - v1.mainboard_arc_to_back_dist)
mainboard_hole_y = mainboard_back_y - v1.mainboard_hole_offset
usb_angle = 270 + v1.mainboard_usb_port_angle_deg
status_led_angle = 289.2
# Two posts, on either side of the usb port, with lips that the board's curved edge is
# pushed up against. These line up the port with its opening in the Cover.
mainboard_stop_angles = (usb_angle - 7.5, usb_angle + 7.5)
mainboard_stop_w = 6
# side of the MistCap that the mister's wires come out of
mister_wire_angle = 225
# Pocket next to the Tank that holds the mister's connector. Unplugging it lets the
# Tank lift out. It's off to the side of the mainboard.
mister_dock_angle = 207

# Four long screws go through the Tray and into the Cover
stack_screw_r = 85.5
stack_screw_angles = (48, 132, 213, 327)
# where the Tray's screw posts meet the Cover's
stack_joint_z = 6
# Three short screws attach the Collar to the Tray. These are separate so that the
# Cover can come off by itself.
collar_screw_angles = (27, 118, 243)

# Well that the Tank drops into. The LED board's opening is too small to fit over all
# of it, so it's in two pieces: the bottom is part of the Tray, and the top is a
# funnel on the Cover. The funnel's tip is inside of the Tray's piece, so spills
# always drain into the terrarium.
# ------------------------------------------------------------------------------
well_outer_r = v1.ledboard_inner_r - 0.7
well_th = 1.5
well_inner_r = well_outer_r - well_th
# just below the top of the ledboard
well_top_z = 2.5
# hole in the Tray's floor. The Tank sits on the ledge around it.
well_hole_r = 36

funnel_tip_r = well_inner_r - 0.3
funnel_tip_th = 1.2
funnel_tip_z = -4.5
# this part has to fit inside of the mainboard's notch and next to the fan
funnel_r = 52.2
funnel_th = 1.6
# where the outside starts to widen at 45 degrees, first over the ledboard and then
# over the mainboard
funnel_cone_z = funnel_tip_r - 39.7
funnel_flare_z = 36
# inside of the funnel, at the top
funnel_top_r = crown_r - cover_plate_th

# Tank and mister
# ------------------------------------------------------------------------------
tank_gap = 0.6
# Six perimeters with a 0.4mm nozzle, so there's no infill for water to seep through
tank_wall_th = 2.5
tank_floor_th = 2.4
tank_top_z = cover_top_z - 3.4
# highest possible water level: overflow slots let anything above this drain out
water_z = cover_top_z - 19
# Recommended water level, about 80% full. This leaves room for tilting the terrarium.
fill_z = 23.3
# The Tank's top slopes in to a neck, so that water can't reach the edge when the
# terrarium is tilted. This is the inside of the neck.
tank_neck_r = 24
tank_neck_th = 2
# Highest point of the slope. The Crown's grip is right above it.
tank_roof_z = cover_top_z - 7.7
# A tab on the outside of the Tank keeps it from turning. It also lines up the notch
# for the mister's wires with the mister's connector.
tank_key_angle = mister_dock_angle - 180
tank_key_w = 8
# surface that the mister's lower o-ring sits in
mister_seat_z = cover_top_z - 13.5
# top surface of the mister disc, which has to stay above the water
mister_disc_z = mister_seat_z + 1.5
assert mister_disc_z - water_z >= 7, "The mister must stay above the water"

# Fan
# ------------------------------------------------------------------------------
# It stands on its edge next to the LED board, and slides into a slot in the Tray. It
# blows away from the middle, into a duct that goes down to the Collar's air jets. This
# is the side that faces the middle.
fan_x = 72.4
fan_h = 10
fan_size = 40
# the duct is in between the fan and this
duct_outer_r = 88.8
duct_w = 36
duct_th = 1.6

# Collar
# ------------------------------------------------------------------------------
# The lid rests on this when it's set down, so it's the lowest point.
collar_bottom_z = -24
# fits inside of the smallest glass
collar_r = 92

# Humidity sensor
# ------------------------------------------------------------------------------
sensor_r = 80.5
sensor_angle = 147

# Exhaust, opposite of the fan. Humid air goes up a duct on the Tray and out of the
# Cover's vent slots. This keeps it away from the electronics.
# ------------------------------------------------------------------------------
exhaust_angle = 180
# inside of the duct
exhaust_w = 26
exhaust_x = -75.2
exhaust_wall_th = 1.6
# The flap's hinge pins are in slots on top of two posts, on the outside of the duct
exhaust_post_w = 3
exhaust_hinge = (-76.76, 37.8)
exhaust_pin_r = 1.2
exhaust_top_z = 45.4
# The duct has a slanted opening that the flap lies on, going down from the
# inner wall. (x, z) of the ends of the slant. The bottom is far enough from the Cover
# that the flap has room to swing open.
exhaust_slant = ((exhaust_x, 38), (-86.5, 12.5))
# the Cover has ribs that stop the flap here, so that it doesn't block the vent slots
exhaust_flap_stop_x = -94.4
# the Cover's vent slots are left out near the exhaust, so the fan doesn't pull humid
# air back in
exhaust_keepout_deg = 25
