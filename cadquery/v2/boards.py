"""LED board and mainboard for v2.

These use STEP files exported from KiCad if they exist, and rough approximations
if not. Run `make build/pcb/v2/mainboard/board.step build/pcb/v2/ledboard/board.step`
to generate them.
"""

import os

import cadquery as cq

import dimensions as v1
from util import box, cylinder, union_all, wedge
from v2 import dims as dim

_BUILD_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "build", "pcb", "v2"
)


def mainboard():
    """Mainboard, with the components facing up and most connectors facing down.
    The center of the curved edge is at the origin, and the bottom of the pcb is at
    z=0. The curved edge faces -y."""
    board = _load_kicad_board("mainboard", origin=(100, 25.53))
    return board if board is not None else _approximate_mainboard()


def ledboard():
    """LED board, with the leds facing down and the first one at +x. The bottom of
    the pcb is at z=0."""
    board = _load_kicad_board("ledboard", origin=(100, 100))
    if board is None:
        board = cylinder(v1.ledboard_outer_r, v1.ledboard_th)
        board = board.cut(cylinder(v1.ledboard_inner_r, v1.ledboard_th))
        connector = box(7.1, 14, 5.5, at=(51.5, 0, v1.ledboard_th))
        connector = connector.rotate_z(146.4)
        board = board.union(connector)
    # flipping it over mirrors the angles of the leds
    board = board.rotate_x(180).translate((0, 0, v1.ledboard_th))
    return board.rotate_z(v1.led0_angle_deg)


def oneboard():
    """LEDs and electronics on one board, with the leds facing down and the USB-C port
    at the back. The bottom of the pcb is at z=0."""
    board = _load_kicad_board("oneboard", origin=(100, 100))
    return board if board is not None else _approximate_oneboard()


def _load_kicad_board(name, origin):
    """`origin` is the point in the KiCad file that gets moved to (0, 0)."""
    path = os.path.join(_BUILD_DIR, name, "board.step")
    if not os.path.exists(path):
        print(f"{path} not found, using an approximate model instead")
        return None
    x, y = origin
    return cq.importers.importStep(path).translate((-x, y, 0))


def _approximate_mainboard():
    side_x = dim.mainboard_w / 2
    pcb = box(dim.mainboard_w, 48, v1.mainboard_th, at=(0, -66.5, 0))
    pcb = pcb.intersect(cylinder(v1.mainboard_arc_r, v1.mainboard_th))
    notch = box(66, 24, v1.mainboard_th, at=(0, dim.mainboard_back_y + 12, 0))
    pcb = pcb.cut(notch)
    pcb = pcb.cut(cylinder(1.6, 5, at=(0, dim.mainboard_hole_y, 0)))
    pcb = pcb.cut(cylinder(1.6, 5, at=(0, -86, 0)))
    usb = box(9, 7.4, 3.2, at=(0, -87, v1.mainboard_th))
    usb = usb.rotate_z(dim.usb_angle - 270)
    esp32 = box(25.5, 18, 3.2, at=(side_x - 12.75, -65, v1.mainboard_th))
    # connectors on the bottom: x, y, width, depth, height
    connectors = [
        (-44, -45.6, 6, 4.5, 6.1),  # mister
        (-27.6, -57.4, 9.9, 4.6, 6.1),  # leds
        (-17.8, -58, 7.4, 5.7, 7.1),  # fan 1
        (-9.3, -58, 7.4, 5.7, 7.1),  # fan 2
        (11.4, -58.3, 10.2, 5.8, 10.1),  # pwm fan
        (19.6, -60.3, 2.6, 10.2, 8.6),  # i2c
        (37.6, -51.3, 8, 4.6, 6.1),  # water sensor
    ]
    below = [box(w, d, h, at=(x, y, -h)) for x, y, w, d, h in connectors]
    return union_all(pcb, [usb, esp32, *below])


def _approximate_oneboard():
    th = v1.mainboard_th
    pcb = cylinder(70, th).union(wedge(88, th, 102).rotate_z(218))
    pcb = pcb.cut(cylinder(47, th)).cut(box(20, 80, th, at=(76, 0, 0)))
    sink = box(11, 35.5, 25, at=(59.5, 0, th))
    sinks = [sink.rotate_z(a) for a in (42, 108, 145.1, 182.2, 219.4, 256.6, 318)]
    leds = [box(3.5, 3.5, 2.3, at=(57.5, 0, -2.3)).rotate_z(a) for a in dim.led_angles]
    usb = box(7.4, 9, 3.2, at=(84.5, 0, th)).rotate_z(dim.usb_angle)
    esp32 = box(18, 25.5, 3.2, at=(77.15, 0, th)).rotate_z(309)
    return union_all(pcb, [*sinks, *leds, usb, esp32])
