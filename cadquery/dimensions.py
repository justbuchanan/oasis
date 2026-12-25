"""Dimensions that more than one part depends on.

Anything that only matters to a single part lives in that part's class instead.
Values shared with the circuit boards live in oasis_constants.py at the repo
root and are re-exported here, so CAD code only ever needs `import dimensions as
dim`.

To see all of the values, including calculated ones: `python dimensions.py`

Lengths are in mm, angles are in degrees.
"""

import math
import os
import sys

# oasis_constants.py lives in the repo root
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir))
from oasis_constants import (
    led0_angle_deg,
    led_count,
    ledboard_inner_r,
    ledboard_outer_r,
    mainboard_usb_port_angle_deg,
)

INCH = 25.4

# Screws
# ------------------------------------------------------------------------------

# wide enough for an M3 screw to slide through
m3_passthrough_hole_r = 3.15 / 2
# slightly smaller than an M3 so the screw can self-tap into the plastic
m3_selftap_hole_r = 2.75 / 2

# Acrylic tube (the terrarium's walls), bent from a 12"x24" sheet
# ------------------------------------------------------------------------------

acrylic_sheet_w = 12 * INCH
acrylic_sheet_l = 24 * INCH
acrylic_sheet_th = 1 / 32 * INCH
# how much the sheet overlaps itself where it's glued into a tube
acrylic_sheet_overlap = 10

# radius of the middle of the sheet: C = 2*pi*r  ->  r = C / (2*pi)
acrylic_tube_r = (acrylic_sheet_l - acrylic_sheet_overlap) / (2 * math.pi)

# Bottom and Top. These are the two "caps" on the ends of the acrylic tube, which
# slides into a circular slot in each of them.
# ------------------------------------------------------------------------------

# thickness of the flat part
cap_th = 4
# thickness of the walls on either side of the tube slot
cap_wall_th = 3
cap_tube_slot_w = 4
# the tube should sit in the middle of the slot
cap_outer_r = acrylic_tube_r + cap_tube_slot_w / 2 + cap_wall_th
cap_inner_r = cap_outer_r - cap_tube_slot_w - 2 * cap_wall_th

# prusa i3 mk3 build area is 210mm x 210mm
assert cap_outer_r < 104, "Too big to print on a prusa i3"
assert ledboard_outer_r < cap_inner_r, "LED board doesn't fit in the Top"

# LED board
# ------------------------------------------------------------------------------

ledboard_th = 1.6
ledboard_center_r = (ledboard_outer_r + ledboard_inner_r) / 2
# The board is rotated a bit so the lights are out of the way of the humidity
# sensor.
# TODO: calculate this from oasis_constants.py and the location of the sensor.
ledboard_rotation_angle = 360 / 5 * 0.5 + 5
# angle of each led (and its optic) once the board is mounted on the underplate
led_angles = [
    led0_angle_deg + i * 360 / led_count + ledboard_rotation_angle
    for i in range(led_count)
]

# Mainboard. The "back" is the straight edge, the "arc" is the curved front edge
# that follows the terrarium's wall.
# TODO: some of this should move to oasis_constants.py
# ------------------------------------------------------------------------------

mainboard_th = 1.6
mainboard_w = 65
# matches the inside of the Top
mainboard_arc_r = cap_inner_r
mainboard_arc_to_back_dist = 35.96
# distances from the back edge
mainboard_button_offset = 15.08
mainboard_hole_offset = 2.96
# how far the barrel jack sticks out past the arc
mainboard_barreljack_overhang = 0.9
mainboard_barreljack_h = 10.95
mainboard_barreljack_w = 8.95

# Interface between Top and Underplate
# ------------------------------------------------------------------------------

top_h = 53
underplate_th = 2
# How far the underplate is recessed into the Top. This keeps the underplate off
# the table when the whole top assembly is set down.
underplate_recess = 3
# distance from the outside of the Top to the far side of the underplate
underplate_z_in_top = top_h - underplate_recess
# Two pegs on the underplate slot into two holes in the Top. The second peg is
# directly opposite the first.
# NOTE: angles here are counter-clockwise from +x in the underplate's frame. The
# Top is modeled upside down, so they're negated there.
mate_peg_r = 4
mate_peg_hole_depth = 7
mate_peg_center_r = 83
mate_peg_angle = 20

# Two screws hold the underplate to the Top, also opposite each other.
underplate_screw_center_r = 83
underplate_screw_angle = -22

# The neck of the water tank passes through a hole in the underplate
tank_neck_r = 22

# Mister, which attaches to the neck of the water tank with 3 screws
# ------------------------------------------------------------------------------

mister_screw_center_r = 14
mister_hole_r = 5

# Humidity sensor
# ------------------------------------------------------------------------------

# distance from the center of the underplate, in the -y direction
sensor_center_r = 70


if __name__ == "__main__":
    for name, value in list(globals().items()):
        if isinstance(value, (int, float, list)) and not name.startswith("_"):
            print(f"{name} = {value}")
