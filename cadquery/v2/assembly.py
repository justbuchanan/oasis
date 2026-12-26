"""Full assembly of the v2 terrarium."""

from dataclasses import dataclass

import cadquery as cq

import dimensions as v1
from hardware.fasteners import m3_screw, oring_12x3, screw_head_h
from hardware.led_optic import LedOptic
from hardware.mister_disc import MisterDisc
from hardware.sensor_board import SensorBoard
from util import box
from v2 import dims as dim
from v2.boards import ledboard, mainboard
from v2.boards import oneboard as oneboard_pcb
from v2.collar import Base, Collar, FalseBottomBase, FalseBottomGrate
from v2.cover import Cover, Crown, dock_bar_h, dock_r, dock_z
from v2.oneboard import (
    OneBoardCover,
    OneBoardTray,
    board_top_z,
    board_z,
    screw_at,
)
from v2.purchased import (
    Fan4010,
    Gasket,
    GlassVase,
    HeatSink,
    WickPlug,
    WickStar,
    mister_wick_z,
    polar,
)
from v2.tank import MistCap, Tank
from v2.tray import (
    ExhaustFlap,
    SensorSpacer,
    Tray,
    at_sensor,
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
    "exhaust_flap": ExhaustFlap,
    "sensor_spacer": SensorSpacer,
    "tank": Tank,
    "mist_cap": MistCap,
    "collar": Collar,
    "base": Base,
    "false_bottom_base": FalseBottomBase,
    "false_bottom_grate": FalseBottomGrate,
}


# These replace the parts with the same names if everything is on one board
ONE_BOARD_PRINTED_PARTS = {"cover": OneBoardCover, "tray": OneBoardTray}


def terrarium_items(one_board=False):
    """`one_board` puts the LEDs and the rest of the electronics on the same board."""
    items = []

    def add(name, shape, material, lift):
        items.append(Item(name, shape, material, lift))

    def up(shape, z):
        return shape.translate((0, 0, z))

    add("base", up(Base().shape, -dim.glass_h - Base.floor_th), "print", -0.7)
    add("glass", GlassVase().shape, "glass", 0)
    false_bottom_z = dim.glass_floor_th - dim.glass_h
    add("false_bottom_base", up(FalseBottomBase().shape, false_bottom_z), "print", 0)
    grate = up(FalseBottomGrate().shape, false_bottom_z + FalseBottomBase.h)
    add("false_bottom_grate", grate, "print", 0)

    # lid, from the bottom up
    add("collar", Collar().shape, "print", 1)
    add("gasket", Gasket().shape, "silicone", 0.5)
    tray = OneBoardTray() if one_board else Tray()
    add("tray", tray.shape, "print_grey", 2)
    add("exhaust_flap", ExhaustFlap().closed(), "print", 2.5)

    optic = LedOptic()
    optic_shape = optic.shape.rotate_z(90).translate((v1.ledboard_center_r, 0, 0))
    for i, angle in enumerate(dim.led_angles):
        optic_z = board_z - optic.h if one_board else dim.tray_floor_z
        shape = up(optic_shape.rotate_z(angle), optic_z)
        add(f"optic{i}", shape, "clear", 2.6)
    if one_board:
        add("oneboard", up(oneboard_pcb(), board_z), "pcb", 3.1)
        at = (*screw_at[:2], board_top_z + screw_head_h)
        add("oneboard_screw", m3_screw(6).rotate_x(180).translate(at), "metal", 3.4)
    else:
        board = ledboard().rotate_z(dim.ledboard_rotation_angle)
        add("ledboard", up(board, dim.tray_floor_z + optic.h), "aluminum", 3.1)
        heatsink = HeatSink().shape.translate((dim.heatsink_r, 0, 0))
        heatsink_z = dim.tray_floor_z + optic.h + v1.ledboard_th
        for i, angle in enumerate(dim.heatsink_angles):
            add(
                f"heatsink{i}",
                up(heatsink.rotate_z(angle), heatsink_z),
                "aluminum",
                3.3,
            )

    sensor = SensorBoard().shape.rotate_z(90).translate((0, 0, sensor_z))
    add("sensor", at_sensor(sensor), "purple", 1.35)
    spacer = up(SensorSpacer().shape, sensor_z + SensorBoard().th)
    add("sensor_spacer", at_sensor(spacer), "print", 1.65)

    fan = Fan4010()

    def place_fan(shape):
        shape = shape.translate((0, 0, -fan.h)).rotate_y(-90)
        z = dim.tray_floor_z + fan.size / 2
        return shape.translate((dim.fan_x, 0, z))

    add("fan", place_fan(fan.shape), "fan", 3.7)
    add("fan_rotor", place_fan(fan.rotor()), "fan_rotor", 3.7)

    if not one_board:
        add("mainboard", up(mainboard(), dim.mainboard_z), "pcb", 3.7)
        screw = m3_screw(10).rotate_x(180)
        screw_z = dim.mainboard_z + v1.mainboard_th + screw_head_h
        for i, y in enumerate(mainboard_clamp_y):
            at = (mainboard_clamp_x, y, screw_z)
            add(f"mainboard_screw{i}", screw.translate(at), "metal", 4.1)

    cover = OneBoardCover() if one_board else Cover()
    add("cover", cover.shape, "print", 5)
    # Rough size of a small 2-pin connector and its plug. The wire on one side goes
    # through the Cover to the mainboard, and the other goes to the mister.
    plug = box(6, 18, 5, at=(dock_r - 5, 0, dock_z + dock_bar_h))
    add("mister_plug", plug.rotate_z(dim.mister_dock_angle), "whiteplastic", 5)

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


COLORS = {
    "print": cq.Color(0.48, 0.55, 0.47),
    "print_grey": cq.Color(0.4, 0.42, 0.43),
    "print_clear": cq.Color(0.8, 0.9, 0.95, 0.6),
    "glass": cq.Color(1, 1, 1, 0.2),
    "clear": cq.Color(1, 1, 1, 0.3),
    "pcb": cq.Color(0, 0.4, 0.2),
    "purple": cq.Color("purple"),
    "brass": cq.Color(0.8, 0.65, 0.3),
}


def terrarium(explode=30, one_board=False):
    asm = cq.Assembly()
    for item in terrarium_items(one_board):
        color = COLORS.get(item.material, cq.Color("gray"))
        loc = cq.Location((0, 0, item.lift * explode))
        asm.add(item.shape, name=item.name, color=color, loc=loc)
    return asm
