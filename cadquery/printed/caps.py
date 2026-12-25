"""Shape shared by the Bottom and Top, and the parts that are nothing more than
that."""

import cadquery as cq

import dimensions as dim
from util import Part


def cap(h, tube_offset):
    """Round pan with a double wall. The acrylic tube slides into the slot
    between the walls and rests at z=`tube_offset`."""
    # slants the edges at the top of the slot for easier insertion of the tube
    chamfer = 1.2
    return (
        cq.Workplane("XZ")
        .hLineTo(dim.cap_outer_r)
        # outer wall
        .vLineTo(h)
        .hLine(-dim.cap_wall_th + chamfer)
        .line(-chamfer, -chamfer)
        # slot
        .vLineTo(tube_offset)
        .hLine(-dim.cap_tube_slot_w)
        .vLineTo(h - chamfer)
        # inner wall
        .line(-chamfer, chamfer)
        .hLine(-dim.cap_wall_th + chamfer)
        .vLineTo(dim.cap_th)
        .hLineTo(0)
        .close()
        .revolve()
    )


class Bottom(Part):
    """Bottom piece of the terrarium. All of the plants and hardscape sit in
    here."""

    def __init__(self):
        self.h = 42
        # note: the tube is only offset by as much as the thickness of the floor
        self.tube_offset = 4

    def _build(self):
        return cap(self.h, self.tube_offset)


class DirtBlocker(Part):
    """Insert for Bottom that prevents dirt and such from getting into the tube
    slot while planting and scaping the terrarium."""

    def _build(self):
        th = 2
        tol = 0.3
        depth = 3
        return (
            cq.Workplane("XZ")
            .moveTo(dim.cap_outer_r, 0)
            .vLine(th)
            .hLine(-dim.cap_wall_th - tol)
            .vLine(depth)
            .hLine(-dim.cap_tube_slot_w + tol * 2)
            .vLine(-depth)
            .hLineTo(dim.cap_inner_r)
            .vLineTo(0)
            .close()
            .revolve()
        )
