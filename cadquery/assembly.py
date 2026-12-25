"""Assemblies that show how all of the parts fit together.

NOTE: unfortunately I couldn't figure out how to use constraints and still show an
exploded view, so every component is positioned manually. `explode` is roughly
the gap between components, and 0 is how it looks when it's put together.
"""

import math

import cadquery as cq

import dimensions as dim
from hardware.acrylic_tube import AcrylicTube
from hardware.blower_fan import BlowerFan
from hardware.circuit_boards import ledboard, mainboard
from hardware.fasteners import m3_screw, oring_12x3, screw_head_h
from hardware.led_optic import LedOptic
from hardware.mister_disc import MisterDisc
from hardware.sensor_board import SensorBoard
from printed import fan_mounts
from printed.caps import Bottom
from printed.mister_cover import MisterCover
from printed.sensor_basket import SensorBasket
from printed.top import Top
from printed.top_plug import TopPlug
from printed.underplate import Underplate
from util import both_sides, cone, polar_array

PRINT_COLOR = cq.Color("blue")
GLASS_COLOR = cq.Color(1, 1, 1, 0.2)
LIGHT_COLOR = cq.Color(1, 0.9, 0.9, 0.2)
LEDBOARD_COLOR = cq.Color("white")
MAINBOARD_COLOR = cq.Color(0, 0.55, 0.29)
SENSOR_BOARD_COLOR = cq.Color("purple")
FAN_COLOR = cq.Color("black")
RUBBER_COLOR = cq.Color("black")
METAL_COLOR = cq.Color("gray")


class Assembly(cq.Assembly):
    """cq.Assembly with a shorthand for adding parts."""

    def place(self, name, shape, color, at=(0, 0, 0)):
        self.add(shape, name=name, color=color, loc=cq.Location(at))


def terrarium(explode=50, show_light_cones=False, vent_holes=False):
    """Full assembly of the terrarium."""
    asm = Assembly()

    bottom = Bottom()
    tube = AcrylicTube()
    asm.place("bottom", bottom.shape, PRINT_COLOR)
    asm.place("tube", tube.shape, GLASS_COLOR, (0, 0, bottom.tube_offset + explode))

    # The Top is modeled upside down, so it and everything attached to it gets
    # flipped over. top_z is the outside surface of the Top. Parts that are
    # attached to it are positioned by their distance below that.
    top = Top(vent_holes=vent_holes)
    top_z = bottom.tube_offset + tube.h + top.tube_offset + 4 * explode
    asm.place("top", top.shape.rotate_x(180), PRINT_COLOR, (0, 0, top_z))

    _add_top_plug(asm, top, top_z, explode)
    _add_mister(asm, top, top_z, explode)
    _add_fans(asm, top_z - explode)
    _add_mainboard(asm, top, top_z, explode)

    asm.add(
        underplate_assembly(explode=explode, show_light_cones=show_light_cones),
        loc=cq.Location((0, 0, top_z - dim.underplate_z_in_top - 2 * explode)),
    )
    return asm


def _add_top_plug(asm, top, top_z, explode):
    plug = TopPlug()
    # leave a small gap below the knob
    plug_z = top_z + plug.knob_h + 0.5 + explode
    asm.place("top_plug", plug.shape.rotate_x(180), PRINT_COLOR, (0, 0, plug_z))

    inlet = top.tank.inlet
    oring_z = top_z - (inlet.h - inlet.oring_z) + explode / 2
    asm.place("top_oring", oring_12x3(), RUBBER_COLOR, (0, 0, oring_z))


def _add_mister(asm, top, top_z, explode):
    # end of the water tank, which the mister is attached to
    tank_z = top_z - top.tank.h

    # half of the o-ring sits in a slot in the tank
    oring_z = tank_z - explode / 2
    asm.place("mister_oring", oring_12x3(), RUBBER_COLOR, (0, 0, oring_z))

    disc_z = tank_z - 3 / 2 - explode
    # the wires point towards the mainboard, on the -y side
    disc = MisterDisc().shape.rotate_x(180).rotate_z(-90)
    asm.place("mister", disc, METAL_COLOR, (0, 0, disc_z))

    # the disc is embedded in the cover
    cover = MisterCover()
    cover_z = disc_z - explode / 2
    asm.place(
        "mister_mount_cover",
        cover.shape.rotate_x(180).rotate_z(-90 + cover.wire_angle),
        PRINT_COLOR,
        (0, 0, cover_z),
    )

    screw = m3_screw(8)
    screw_z = cover_z - cover.th - screw_head_h - explode / 3
    screw = screw.translate((dim.mister_screw_center_r, 0, 0))
    for i, s in enumerate(polar_array(screw.rotate_z(-top.tank_rotation), 3)):
        asm.place(f"mister_screw_{i}", s, METAL_COLOR, (0, 0, screw_z))


def _add_fans(asm, z):
    fan = fan_mounts.place_in_top(BlowerFan().shape).rotate_x(180)
    for i, f in enumerate(both_sides(fan)):
        asm.place(f"fan{i + 1}", f, FAN_COLOR, (0, 0, z))


def _add_mainboard(asm, top, top_z, explode):
    # the component side of the board rests against the mount post
    board_z = top_z - top.mainboard_z - dim.mainboard_th - explode
    asm.place(
        "mainboard",
        mainboard().rotate_z(-90),
        MAINBOARD_COLOR,
        (0, -top.mainboard_back_y, board_z),
    )
    asm.place(
        "mainboard_screw",
        m3_screw(8),
        METAL_COLOR,
        (0, -top.mainboard_screw_y, board_z - screw_head_h - explode / 4),
    )


def underplate_assembly(explode=0, show_light_cones=False):
    """Underplate and everything that's attached to it. z=0 is the bottom of the
    underplate."""
    asm = Assembly()
    underplate = Underplate()
    asm.place("underplate", underplate.shape, PRINT_COLOR)

    # leds and optics
    optic = LedOptic()
    asm.place(
        "ledboard",
        ledboard().rotate_z(dim.ledboard_rotation_angle),
        LEDBOARD_COLOR,
        (0, 0, underplate.th + optic.h + explode),
    )
    optic_shape = optic.shape.rotate_z(90).translate((dim.ledboard_center_r, 0, 0))
    optic_z = underplate.th + explode / 2
    for i, angle in enumerate(dim.led_angles):
        asm.place(
            f"optic{i}", optic_shape.rotate_z(angle), GLASS_COLOR, (0, 0, optic_z)
        )

    if show_light_cones:
        cone_l = 300
        cone_r = math.tan(math.radians(optic.beam_angle / 2)) * cone_l
        # the tip of the cone is at the led
        light = cone(cone_r, 0, cone_l, at=(dim.ledboard_center_r, 0, -cone_l))
        for i, angle in enumerate(dim.led_angles):
            asm.place(
                f"light{i}",
                light.rotate_z(angle),
                LIGHT_COLOR,
                (0, 0, optic_z + optic.h),
            )

    # humidity sensor
    basket = SensorBasket()
    basket_z = -basket.h - explode
    sensor_z = -basket.h + basket.sensor_board_z - explode / 3
    asm.place(
        "sensor_basket",
        basket.shape,
        PRINT_COLOR,
        (0, -dim.sensor_center_r, basket_z),
    )
    asm.place(
        "sht30_board",
        SensorBoard().shape,
        SENSOR_BOARD_COLOR,
        (0, -dim.sensor_center_r, sensor_z),
    )

    # screws that attach the underplate to the Top
    screw = (
        m3_screw(20)
        .translate((dim.underplate_screw_center_r, 0, 0))
        .rotate_z(dim.underplate_screw_angle)
    )
    for i, s in enumerate(both_sides(screw)):
        asm.place(f"mount_screw_{i + 1}", s, METAL_COLOR, (0, 0, -explode))

    return asm
