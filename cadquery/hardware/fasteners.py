"""Screws and o-rings."""

import cadquery as cq

from util import cylinder

# height of an M3 screw's head
screw_head_h = 2.95


def m3_screw(length):
    """Rough approximation of an M3 screw. The top of its head is at z=0 and the
    shaft points towards +z."""
    screw = cylinder(5.43 / 2, screw_head_h).union(
        cylinder(2.92 / 2, length, at=(0, 0, screw_head_h))
    )
    hex_socket = cq.Workplane("XY").polygon(6, 3).extrude(2.4)
    return screw.cut(hex_socket)


def oring_12x3(tol=0.0):
    """12x3 o-ring, centered on z=0.

    From this metric assortment: https://www.amazon.com/dp/B08QM9L9J5

    The rubber has a diameter of 3mm and the inner diameter of the ring is 12mm.
    `tol` is added to the radius of the rubber, for cutting out o-ring slots.
    """
    rubber_r = 3 / 2
    inner_r = 12 / 2
    return (
        cq.Workplane("XZ")
        .moveTo(inner_r + rubber_r, 0)
        .circle(rubber_r + tol)
        .revolve()
    )
