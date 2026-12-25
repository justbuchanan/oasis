"""How the two blower fans are held between the Top and the Underplate.

Both parts have solid blocks on their +x and -x sides that meet in the middle and
clamp the fans in place. Pockets for the fans and channels for airflow are cut
out of these blocks.

A fan is modeled lying flat (see `BlowerFan`). `place_in_top()` and
`place_in_underplate()` move it (or one of its cutters) to where it's mounted on
the +x side. Use `util.both_sides()` to get the other one.
"""

import dimensions as dim
from util import box, cylinder

fan_angle = 150
# NOTE: this was 89 for the first print, which was too tight to the edge.
fan_x = 87
fan_z = 22 + dim.cap_th

# Height of the blocks, measured from z=0 of each part. The Top's is as high as
# it can be without entrapping a corner of the fan. The underplate's fills the
# rest of the space.
top_block_h = 31
underplate_block_h = dim.underplate_z_in_top - top_block_h

# direction that air comes into the fan from
_inlet_angle = -60


def fan_blocks(r, h):
    """Blocks on both sides, bounded by a circle with radius `r`. They leave
    room for the ledboard in the middle."""
    ledboard_gap = 0.5
    middle_w = 2 * (dim.ledboard_outer_r + ledboard_gap)
    return cylinder(r, h).cut(box(middle_w, 2 * r + 2, h))


def airflow_paths(fan):
    return [fan.inlet_path(_inlet_angle), fan.outlet_path()]


def place_in_top(shape):
    return (
        shape.rotate_x(180)
        .rotate_z(fan_angle)
        .rotate_y(90)
        .translate((fan_x, 0, fan_z))
    )


def place_in_underplate(shape):
    # the underplate is upside down relative to the Top
    return place_in_top(shape).rotate_x(180).translate((0, 0, dim.underplate_z_in_top))
