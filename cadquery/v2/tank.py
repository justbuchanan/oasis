import cadquery as cq

from hardware.fasteners import oring_12x3
from util import Part, box, cut_all, cylinder, polar_array, union_all
from v2 import dims as dim
from v2.purchased import WickStar, mister_wick_z, ring


class Tank(Part):
    """Open water tank that lifts out of the top of the lid.

    The mister sits on top of a chimney in the middle, above the water, and sprays
    down through it. Felt wicks bring water up to it, so there's never any water
    pressure on the disc.

    Printed right side up, without supports.
    """

    chimney_bottom_r = 20
    chimney_th = 1.8
    head_r = 11.5
    rim_r = dim.well_upper_r + 0.3

    def __init__(self):
        inset = dim.well_th + dim.tank_gap
        self.lower_r = dim.well_lower_r - inset
        self.upper_r = dim.well_upper_r - inset
        self.bottom_z = dim.tray_floor_z
        self.top_z = dim.tank_top_z
        self.cone_z = dim.well_cone_z + 1.6

    def _build(self):
        tank = self._bowl().union(self._chimney())
        tank = tank.cut(self._chimney_bore())
        tank = tank.cut(oring_12x3(tol=0.1).translate((0, 0, dim.mister_seat_z + 0.2)))
        tank = union_all(tank, self._bayonet_lugs())
        return cut_all(tank, self._overflow())

    def _bowl(self):
        th = dim.tank_wall_th
        rise = self.upper_r - self.lower_r
        floor_z = self.bottom_z + th
        return (
            cq.Workplane("XZ")
            .moveTo(0, self.bottom_z)
            .hLineTo(self.lower_r)
            .vLineTo(self.cone_z)
            .line(rise, rise)
            # the rim covers the gap between the well and the cover
            .vLineTo(self.top_z - 3.9)
            .lineTo(self.rim_r, self.top_z - 1.2)
            .vLineTo(self.top_z)
            .hLineTo(self.upper_r - th)
            .vLineTo(self.cone_z + rise + th * 0.4)
            .line(-rise, -rise)
            .vLineTo(floor_z)
            .hLineTo(0)
            .close()
            .revolve()
        )

    def _chimney(self):
        r = self.chimney_bottom_r + self.chimney_th
        seat = dim.mister_seat_z
        return (
            cq.Workplane("XZ")
            .moveTo(0, self.bottom_z)
            .hLineTo(r)
            .lineTo(self.head_r, seat - 9)
            .vLineTo(seat)
            .hLineTo(0)
            .close()
            .revolve()
        )

    def _chimney_bore(self):
        seat = dim.mister_seat_z
        return (
            cq.Workplane("XZ")
            .moveTo(0, self.bottom_z)
            .hLineTo(self.chimney_bottom_r)
            .lineTo(6.2, seat - 3)
            .vLineTo(seat)
            .hLineTo(0)
            .close()
            .revolve()
        )

    def _bayonet_lugs(self):
        lug = cylinder(1.4, 2.4).rotate_y(90)
        z = dim.mister_seat_z - 4.5
        return polar_array(lug.translate((self.head_r - 1, 0, z)), 2)

    def _overflow(self):
        """If it's overfilled, water runs down the outside of the tank and into the
        terrarium before it can reach the mister."""
        hole = cylinder(2.5, 20).rotate_y(90)
        # lowest point of the hole is at the maximum water level
        hole = hole.translate((self.upper_r - 10, 0, dim.water_z + 2.5))
        groove = box(12, 5, 1, at=(self.lower_r - 3, 0, self.bottom_z))
        return [
            *[h.rotate_z(45) for h in polar_array(hole, 4)],
            *[g.rotate_z(45) for g in polar_array(groove, 4)],
        ]


class MistCap(Part):
    """Twist-lock cap that holds the mister and wicks on top of the Tank's
    chimney. It stops at a fixed height, so it can't be overtightened. Also the
    handle for lifting out the Tank.

    z=0 is the bottom edge.
    """

    th = 1.6
    h = 17

    def __init__(self):
        self.inner_r = Tank.head_r + 0.4
        self.outer_r = self.inner_r + 2.2
        self.z = mister_wick_z + WickStar.th - 0.4 - self.h + self.th

    def _build(self):
        cap = cylinder(self.outer_r, self.h).edges(">Z").chamfer(0.8)
        cap = cap.cut(cylinder(self.inner_r, self.h - self.th))
        # openings for the four wicks, and for the mister's wires
        window_h = 7.4
        window = box(
            40, WickStar.arm_w + 1, window_h, at=(20, 0, self.h - self.th - window_h)
        )
        cap = cut_all(cap, polar_array(window.rotate_z(45), 4))
        # L-shaped slots for the bayonet lugs
        lug_z = dim.mister_seat_z - 4.5 - self.z
        down = box(6, 3.2, lug_z + 1.6, at=(self.inner_r + 1, 0, 0))
        turn = ring(self.outer_r + 1, self.inner_r - 0.5, 3.2, at=(0, 0, lug_z - 1.6))
        keep = (
            cq.Workplane("XY")
            .polyline([(0, 0), (30, -3.2), (30, 18), (0, 0)])
            .close()
            .extrude(20)
        )
        # locked when the lugs are at 0 and 180 degrees
        slots = [down.rotate_z(-24), turn.intersect(keep).rotate_z(-24)]
        return cut_all(cap, [s.rotate_z(a) for s in slots for a in (0, 180)])
