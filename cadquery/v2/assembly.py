"""Full assembly of the v2 terrarium."""

from dataclasses import dataclass

import cadquery as cq

import dimensions as v1
from hardware.circuit_boards import ledboard, mainboard
from hardware.fasteners import m3_screw, oring_12x3, screw_head_h
from hardware.led_optic import LedOptic
from hardware.mister_disc import MisterDisc
from hardware.sensor_board import SensorBoard
from v2 import dims as dim
from v2.collar import Base, Bumpers, Collar, nozzle_x
from v2.cover import Cover, Crown
from v2.purchased import (
    Fan4010,
    Flap,
    Gasket,
    GlassVase,
    WickPlug,
    WickStar,
    mister_wick_z,
    polar,
)
from v2.tank import MistCap, Tank
from v2.tray import SensorCap, Tray, sensor_ledge_h, sensor_pocket_h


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
    "sensor_cap": SensorCap,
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
    flap = (
        Flap().shape.rotate_y(7).translate((nozzle_x + 1.3, 0, dim.tray_bottom_z - 0.1))
    )
    add("flap", flap, "silicone", 1.35)
    add("gasket", Gasket().shape, "silicone", 0.5)
    add("tray", Tray().shape, "print_grey", 2)

    optic = LedOptic()
    optic_shape = optic.shape.rotate_z(90).translate((v1.ledboard_center_r, 0, 0))
    for i, angle in enumerate(dim.led_angles):
        shape = up(optic_shape.rotate_z(angle), dim.tray_floor_z)
        add(f"optic{i}", shape, "clear", 2.6)
    board = ledboard().rotate_z(dim.ledboard_rotation_angle)
    add("ledboard", up(board, dim.tray_floor_z + optic.h), "aluminum", 3.1)

    def at_sensor(shape):
        return shape.translate((dim.sensor_r, 0, 0)).rotate_z(dim.sensor_angle)

    sensor = (
        SensorBoard()
        .shape.rotate_z(90)
        .translate((0, 0, dim.tray_floor_z + sensor_ledge_h))
    )
    add("sensor", at_sensor(sensor), "purple", 2.45)
    cap = SensorCap().shape.translate((0, 0, dim.tray_floor_z + sensor_pocket_h))
    add("sensor_cap", at_sensor(cap), "print", 2.8)

    fan = Fan4010()
    fan_at = (dim.fan_x, 0, dim.fan_z)
    add("fan", fan.shape.translate(fan_at), "fan", 3.5)
    add("fan_rotor", fan.rotor().translate(fan_at), "fan_rotor", 3.5)

    pcb = mainboard().rotate_z(-90)
    add(
        "mainboard",
        pcb.translate((0, dim.mainboard_back_y, dim.mainboard_z)),
        "pcb",
        3.7,
    )
    screw = m3_screw(8).rotate_x(180)
    screw_y = dim.mainboard_back_y - v1.mainboard_hole_offset
    screw_z = dim.mainboard_z + v1.mainboard_th + screw_head_h
    add("mainboard_screw", screw.translate((0, screw_y, screw_z)), "metal", 4.1)

    add("cover", Cover().shape, "print", 5)

    # water and mist, which lift out of the top
    add("tank", Tank().shape, "print_clear", 6)
    lower_oring_z = dim.mister_seat_z
    add("oring_lower", up(oring_12x3(), lower_oring_z), "rubber", 6.35)
    disc = MisterDisc().shape.rotate_z(-45)
    add("mister", up(disc, dim.mister_disc_z), "brass", 6.6)
    upper_oring_z = dim.mister_disc_z + 0.7 + 1.5
    add("oring_upper", up(oring_12x3(), upper_oring_z), "rubber", 6.85)
    add("wick_plug", up(WickPlug().shape, dim.mister_disc_z + 0.7), "felt", 7.1)
    add("wick_star", up(WickStar().shape, mister_wick_z), "felt", 7.4)
    mist_cap = MistCap()
    add("mist_cap", up(mist_cap.shape, mist_cap.z), "print", 7.9)
    add("crown", Crown().shape, "print", 8.5)

    # these hold the whole lid together
    screw = m3_screw(25)
    head_z = dim.tray_bottom_z - Collar.tab_th - screw_head_h
    for i, angle in enumerate(dim.stack_screw_angles):
        at = polar(dim.stack_screw_r, angle, head_z)
        add(f"stack_screw{i}", screw.translate(at), "metal", 0.75)
    return items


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
