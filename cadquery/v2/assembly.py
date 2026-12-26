"""Full assembly of the v2 terrarium."""

from dataclasses import dataclass

import cadquery as cq

import dimensions as v1
from hardware.fasteners import m3_screw, oring_12x3, screw_head_h
from hardware.led_optic import LedOptic
from hardware.mister_disc import MisterDisc
from hardware.sensor_board import SensorBoard
from util import box, cut_all, cylinder
from v2 import dims as dim
from v2.boards import ledboard, mainboard
from v2.collar import (
    Base,
    Bumpers,
    Collar,
    nozzle_rib_h,
    nozzle_tilt,
    nozzle_w,
    nozzle_x,
)
from v2.cover import Cover, Crown, ResetPlug, dock_r, dock_z
from v2.purchased import (
    Fan4010,
    Gasket,
    GlassVase,
    WickPlug,
    WickStar,
    flap,
    mister_wick_z,
    polar,
)
from v2.tank import MistCap, Tank
from v2.tray import (
    SensorSpacer,
    Tray,
    at_sensor,
    exhaust_peg_y,
    exhaust_peg_z,
    mainboard_clamp_x,
    mainboard_clamp_y,
    sensor_z,
)


@dataclass
class Item:
    """`shape` is in its final position. `lift` is how far it moves up in an
    exploded view, in multiples of the `explode` distance."""

    name: str
    shape: cq.Workplane
    material: str
    lift: float


PRINTED_PARTS = {
    "cover": Cover,
    "crown": Crown,
    "tray": Tray,
    "sensor_spacer": SensorSpacer,
    "reset_plug": ResetPlug,
    "tank": Tank,
    "mist_cap": MistCap,
    "collar": Collar,
    "base": Base,
}


def terrarium_items():
    items = []

    def add(name, shape, material, lift):
        items.append(Item(name, shape, material, lift))

    def up(shape, z):
        return shape.translate((0, 0, z))

    add("base", up(Base().shape, -dim.glass_h - Base.floor_th), "print", -0.7)
    add("glass", GlassVase().shape, "glass", 0)

    # lid, from the bottom up
    add("collar", Collar().shape, "print", 1)
    add("bumpers", Bumpers().shape, "rubber", 1)
    add("flap", _nozzle_flap(), "silicone", 1.35)
    add("gasket", Gasket().shape, "silicone", 0.5)
    add("tray", Tray().shape, "print_grey", 2)
    add("exhaust_flap", _exhaust_flap(), "silicone", 2.3)

    optic = LedOptic()
    optic_shape = optic.shape.rotate_z(90).translate((v1.ledboard_center_r, 0, 0))
    for i, angle in enumerate(dim.led_angles):
        shape = up(optic_shape.rotate_z(angle), dim.tray_floor_z)
        add(f"optic{i}", shape, "clear", 2.6)
    board = ledboard().rotate_z(dim.ledboard_rotation_angle)
    add("ledboard", up(board, dim.tray_floor_z + optic.h), "aluminum", 3.1)

    sensor = SensorBoard().shape.rotate_z(90).translate((0, 0, sensor_z))
    add("sensor", at_sensor(sensor), "purple", 1.35)
    spacer = up(SensorSpacer().shape, sensor_z + SensorBoard().th)
    add("sensor_spacer", at_sensor(spacer), "print", 1.65)

    fan = Fan4010()
    fan_at = (dim.fan_x, 0, dim.fan_z)
    add("fan", fan.shape.translate(fan_at), "fan", 3.5)
    add("fan_rotor", fan.rotor().translate(fan_at), "fan_rotor", 3.5)

    add("mainboard", up(mainboard(), dim.mainboard_z), "pcb", 3.7)
    screw = m3_screw(8).rotate_x(180)
    screw_z = dim.mainboard_z + v1.mainboard_th + screw_head_h
    for i, y in enumerate(mainboard_clamp_y):
        at = (mainboard_clamp_x, y, screw_z)
        add(f"mainboard_screw{i}", screw.translate(at), "metal", 4.1)

    add("cover", Cover().shape, "print", 5)
    # Rough size of a small 2-pin connector and its plug. The wire on one side goes
    # through the Cover to the mainboard, and the other goes to the mister.
    plug = box(6, 18, 5, at=(dock_r - 5, 0, dock_z))
    add("mister_plug", plug.rotate_z(dim.mister_dock_angle), "whiteplastic", 5)
    plug = up(ResetPlug().shape, dim.cover_top_z)
    plug = plug.translate((0, dim.mainboard_button_y, 0))
    add("reset_plug", plug, "print", 5.4)

    # water and mist, which lift out of the top
    add("tank", Tank().shape, "print_clear", 6)
    lower_oring_z = dim.mister_seat_z
    add("oring_lower", up(oring_12x3(), lower_oring_z), "rubber", 6.35)
    disc = MisterDisc().shape.rotate_z(dim.mister_wire_angle)
    add("mister", up(disc, dim.mister_disc_z), "brass", 6.6)
    upper_oring_z = dim.mister_disc_z + 0.7 + 1.5
    add("oring_upper", up(oring_12x3(), upper_oring_z), "rubber", 6.85)
    add("wick_plug", up(WickPlug().shape, dim.mister_disc_z + 0.7), "felt", 7.1)
    add("wick_star", up(WickStar().shape, mister_wick_z), "felt", 7.4)
    mist_cap = MistCap()
    add("mist_cap", up(mist_cap.shape, mist_cap.z), "print", 7.9)
    add("crown", Crown().shape, "print", 8.5)

    # these hold the Tray to the Cover
    screw = m3_screw(25)
    head_z = dim.tray_bottom_z - screw_head_h
    for i, angle in enumerate(dim.stack_screw_angles):
        at = polar(dim.stack_screw_r, angle, head_z)
        add(f"stack_screw{i}", screw.translate(at), "metal", 0.75)
    # and these hold the Collar to the Tray
    screw = m3_screw(10)
    for i, angle in enumerate(dim.collar_screw_angles):
        at = polar(dim.stack_screw_r, angle, head_z - Collar.tab_th)
        add(f"collar_screw{i}", screw.translate(at), "metal", 0.6)
    return items


def _nozzle_flap():
    """Check valve for the fan. The top is folded over and clamped underneath the Tray,
    and the rest hangs over the nozzle's opening."""
    x = nozzle_x - nozzle_rib_h
    top, bottom = dim.tray_bottom_z - 0.2, dim.collar_bottom_z + 1
    tilt = nozzle_tilt / (dim.tray_bottom_z - dim.collar_bottom_z)
    fold = (x + nozzle_tilt, top)
    path = [(dim.duct_x[0] - 0.8, top), fold, (x + tilt, bottom)]
    return flap(path, nozzle_w - 2)


def _exhaust_flap():
    """Check valve for the exhaust. Hangs from two pegs and lies on the slanted opening
    of the Tray's exhaust duct."""
    (x0, z0), (x1, z1) = dim.exhaust_slant
    # a bit of space, so that it doesn't overlap
    x0, x1 = x0 - 0.1, x1 - 0.1
    sheet = flap(
        [(x0, exhaust_peg_z + 2), (x0, z0), (x1 + 0.6, z1 + 1)], exhaust_flap_w
    )
    holes = box(10, 4.4, 3.4, at=(x0, 0, exhaust_peg_z - 1))
    sheet = cut_all(sheet, [holes.translate((0, y, 0)) for y in exhaust_peg_y])
    # the bottom corners are cut off to get past the Cover
    return sheet.intersect(cylinder(dim.cover_bore_r - 1, 100, at=(0, 0, -20)))


exhaust_flap_w = dim.exhaust_w + 2

COLORS = {
    "print": cq.Color(0.12, 0.13, 0.14),
    "print_grey": cq.Color(0.4, 0.42, 0.43),
    "print_clear": cq.Color(0.8, 0.9, 0.95, 0.6),
    "glass": cq.Color(1, 1, 1, 0.2),
    "clear": cq.Color(1, 1, 1, 0.3),
    "pcb": cq.Color(0, 0.4, 0.2),
    "purple": cq.Color("purple"),
    "brass": cq.Color(0.8, 0.65, 0.3),
}


def terrarium(explode=30):
    asm = cq.Assembly()
    for item in terrarium_items():
        color = COLORS.get(item.material, cq.Color("gray"))
        loc = cq.Location((0, 0, item.lift * explode))
        asm.add(item.shape, name=item.name, color=color, loc=loc)
    return asm
