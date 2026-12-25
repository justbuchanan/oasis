"""LED board and mainboard.

Each board has two models: the "real" one, which is a STEP file exported from
KiCad, and an approximation to fall back on if the STEP file hasn't been
generated. Run `make build/pcb/main/pcb.step build/pcb/ledboard/ledboard.step` to
generate them.
"""

import math
import os

import cadquery as cq

import dimensions as dim
from util import box, polar_array, union_all

_BUILD_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), os.pardir, os.pardir, "build", "pcb"
)


def ledboard(prefer_kicad=True):
    """LED board, with the leds facing down. The bottom of the pcb is at z=0."""
    if prefer_kicad:
        board = _load_kicad_board("ledboard/ledboard.step")
        if board is not None:
            # Flip it over so the leds face down. This mirrors the angles of the
            # leds, so rotate the first one back to where it's supposed to be.
            board = board.rotate_x(180).translate((0, 0, dim.ledboard_th))
            return board.rotate_z(2 * dim.led0_angle_deg)
    return _approximate_ledboard()


def mainboard(prefer_kicad=True):
    """Mainboard, with the components facing up. The curved front edge faces +x.
    The middle of the back edge is at the origin and the bottom of the pcb is at
    z=0."""
    if prefer_kicad:
        board = _load_kicad_board("main/pcb.step")
        if board is not None:
            return board.translate((-board.val().BoundingBox().xmin, 0, 0))
    return _approximate_mainboard()


def _load_kicad_board(path):
    """Load a STEP file and center it on the z axis."""
    path = os.path.join(_BUILD_DIR, path)
    if not os.path.exists(path):
        print(f"{path} not found, using an approximate model instead")
        return None
    board = cq.importers.importStep(path)
    center = board.val().BoundingBox().center
    return board.translate((-center.x, -center.y, 0))


def _approximate_ledboard():
    board = (
        cq.Workplane("XY")
        .circle(dim.ledboard_outer_r)
        .circle(dim.ledboard_inner_r)
        .extrude(dim.ledboard_th)
    )
    led = _cree_xte().rotate_x(180).translate((dim.ledboard_center_r, 0, 0))
    leds = polar_array(led.rotate_z(dim.led0_angle_deg), dim.led_count)
    return union_all(board, leds)


def _cree_xte():
    """https://downloads.cree-led.com/files/ds/x/XLamp-XTE.pdf"""
    size = 3.45
    h = 0.83
    lens_r = 1.53
    lens = cq.Workplane("XY").sphere(lens_r).cut(box(10, 10, 10, at=(0, 0, -10)))
    return box(size, size, h).union(lens.translate((0, 0, h)))


def _approximate_mainboard():
    arc_r = dim.mainboard_arc_r
    back_x = arc_r - dim.mainboard_arc_to_back_dist
    side_y = dim.mainboard_w / 2
    # x coordinate where the sides meet the arc
    corner_x = math.sqrt(arc_r**2 - side_y**2)
    return (
        cq.Workplane("XY")
        .moveTo(back_x, side_y)
        .lineTo(corner_x, side_y)
        .threePointArc((arc_r, 0), (corner_x, -side_y))
        .lineTo(back_x, -side_y)
        .close()
        .extrude(dim.mainboard_th)
        .translate((-back_x, 0, 0))
    )
