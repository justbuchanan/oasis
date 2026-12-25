"""Test prints and demo assemblies.

None of these are used in the final design. The test prints are small pieces that
make it quick to check that things fit together before printing the full parts.
"""

import cadquery as cq

import dimensions as dim
from assembly import METAL_COLOR, PRINT_COLOR, RUBBER_COLOR, Assembly
from hardware.fasteners import m3_screw, oring_12x3
from hardware.mister_disc import MisterDisc
from honeycomb import circle_of_hexagons
from printed.mister_cover import MisterCover, mister_flange
from printed.sensor_basket import SensorBasket
from printed.top import Top
from printed.top_plug import TopPlug, TopPlugInlet
from printed.underplate import Underplate, ledboard_clip
from util import box, cut_all, cutaway, cylinder, polar_array, wedge

# Test prints
# ------------------------------------------------------------------------------


def mainboard_mount_test():
    """Section of the Top, for checking the fit of the mainboard."""
    return Top().shape.intersect(box(23, 65, 17, at=(0, 80, 0)))


def ledboard_clip_test():
    """For checking that the ledboard clips fit."""
    angle = 20
    base = wedge(dim.ledboard_outer_r + 3, 2, angle, inner_r=40)
    return base.union(ledboard_clip(angle))


def optic_mount_test():
    """Section of the Underplate, for checking that the led optic fits."""
    underplate = Underplate()
    section = cylinder(
        underplate.optic_wall_r,
        underplate.th + underplate.optic_wall_h,
        at=(dim.ledboard_center_r, 0, 0),
    )
    return underplate.shape.intersect(section.rotate_z(dim.led_angles[0]))


def sensor_basket_mount_test():
    """For checking that the SensorBasket attaches to the Underplate."""
    basket = SensorBasket()
    plate = cylinder(basket.outer_r + 1.5, dim.underplate_th)
    return cut_all(plate, basket.underplate_cutters())


def honeycomb_test():
    """Disc with the same size of vent holes as the Top."""
    th = 4
    return cut_all(
        cylinder(32, th), circle_of_hexagons(r=30, h=th, hex_diameter=8, spacing=2)
    )


def mister_base_test():
    """Mates with the MisterCover, in place of the water tank."""
    th = 4
    base = mister_flange(th, dim.m3_selftap_hole_r)
    return base.cut(oring_12x3(tol=0.1).translate((0, 0, th)))


# Demo assemblies
# ------------------------------------------------------------------------------


def mister_demo():
    """How the mister is attached."""
    cover = MisterCover()
    asm = Assembly()
    asm.place("bottom", mister_base_test(), PRINT_COLOR)
    asm.place("oring", oring_12x3(), RUBBER_COLOR, (0, 0, 4.5))
    disc = MisterDisc().shape.rotate_z(cover.wire_angle)
    asm.place("disc", disc, cq.Color("white"), (0, 0, 6.5))
    asm.place("top", cover.shape, PRINT_COLOR, (0, 0, 10))

    screw = m3_screw(8).rotate_x(180).translate((dim.mister_screw_center_r, 0, 17))
    for i, s in enumerate(polar_array(screw, 3)):
        asm.place(f"screw{i}", s, METAL_COLOR)
    return asm


def top_plug_demo(explode=0, halve=True):
    """How the TopPlug and its inlet fit together."""

    def view(shape):
        return cutaway(shape, remove="+y") if halve else shape

    plug = TopPlug()
    inlet = TopPlugInlet(plug)

    asm = Assembly()
    # TODO: why doesn't the cutaway work on the plug? It works if I remove the
    # threads just a bit...
    asm.place(
        "plug",
        view(plug.shape.rotate_x(180).rotate_z(50)),
        PRINT_COLOR,
        (0, 0, inlet.h + 1 + plug.knob_h + explode),
    )
    asm.place("inlet", view(inlet.shape), PRINT_COLOR)
    asm.place(
        "oring",
        view(oring_12x3()),
        RUBBER_COLOR,
        (0, 0, inlet.oring_z + explode * 2 / 3),
    )
    return asm
