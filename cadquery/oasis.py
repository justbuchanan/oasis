"""3D model design for the Oasis terrarium.

This is the file to open in CQ-editor. See README.md for how the code is
organized, and https://oasis-terrarium.com/docs/3dmodel/ to see how things come
together.

------------ TODO -----------
- fitment of oring in TopPlugInlet is ok, but could be better.
- consider moving the side vent holes down lower to increase ventilation
- make it impossible to attach the underplate in the wrong direction. Right now
  it's possible to do it right and to do it 180deg off from right.
- similar to the vertical wall/ring around the entire underplate, consider doing
  the same around the inside of the entire top.
- add text labels for:
  - micro usb
  - 18v dc
"""

from assembly import terrarium, underplate_assembly
from demos import (
    honeycomb_test,
    ledboard_clip_test,
    mainboard_mount_test,
    mister_base_test,
    mister_demo,
    optic_mount_test,
    sensor_basket_mount_test,
    top_plug_demo,
)
from printed.caps import Bottom, DirtBlocker
from printed.mister_cover import MisterCover
from printed.sensor_basket import SensorBasket
from printed.top import Top
from printed.top_plug import TopPlug
from printed.underplate import Underplate
from v2.assembly import terrarium as v2_terrarium

# Parts to export for 3d printing, in the orientation that they're printed in. The
# makefile uses these names, for example `make build/cadquery/top.step`.
PRINTED_PARTS = {
    "bottom": lambda: Bottom().shape,
    "top": lambda: Top(vent_holes=True).shape,
    "underplate": lambda: Underplate().shape,
    "top_plug": lambda: TopPlug().shape,
    "mister_mount_cover": lambda: MisterCover().shape.rotate_x(180),
    "sensor_basket": lambda: SensorBasket().shape,
    "dirt_blocker": lambda: DirtBlocker().shape,
}


# Change this to view something else, for example `Top().shape`,
# `underplate_assembly(explode=20)`, `mainboard_mount_test()`, or
# `v2_terrarium()`. The full terrarium
# can take a while to render.
if __name__ == "__cq_main__":
    t = terrarium(explode=50)
