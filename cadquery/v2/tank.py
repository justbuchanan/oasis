import cadquery as cq

from hardware.fasteners import oring_12x3
from util import Part, box, cone, cut_all, cylinder, polar_array, union_all
from v2 import dims as dim
from v2.purchased import WickStar, mister_wick_z, ring


class Tank(Part):
    """Open water tank that lifts out of the top of the lid.

    The mister sits on top of a chimney in the middle, above the water, and sprays
    down through it. Felt wicks bring water up to it, so there's never any water
    pressure on the disc.

    To help it print watertight, the walls have the same thickness everywhere below
    the waterline, the corners of the floor are sloped, and there are no holes or
    grooves below the waterline.

    Printed right side up, without supports.
    """

    chimney_bottom_r = 20
    # top of the chimney, inside and outside
    bore_top_r = 6.2
    head_r = 11.5
    rim_r = dim.well_upper_r + 0.3
    # angles of the overflow slots, in between the wicks and bayonet lugs
    overflow_angles = (90, 270)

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
        tank = union_all(tank, [*self._bayonet_lugs(), self._fill_post()])
        return cut_all(tank, self._overflow())

    def _bowl(self):
        th = dim.tank_wall_th
        rise = self.upper_r - self.lower_r
        floor_z = self.bottom_z + dim.tank_floor_th
        corner = 3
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
            .vLineTo(floor_z + corner)
            .line(-corner, -corner)
            .hLineTo(0)
            .close()
            .revolve()
        )

    def _chimney(self):
        seat = dim.mister_seat_z
        head_z = seat - 8.2
        floor_z = self.bottom_z + dim.tank_floor_th
        corner = 1.6

        def r(z):
            return self._bore_r(z) + dim.tank_wall_th

        return (
            cq.Workplane("XZ")
            .moveTo(0, self.bottom_z)
            .hLineTo(r(floor_z) + corner)
            .vLineTo(floor_z)
            .lineTo(r(floor_z + corner), floor_z + corner)
            .lineTo(r(head_z - 1), head_z - 1)
            .lineTo(self.head_r, head_z)
            .vLineTo(seat)
            .hLineTo(0)
            .close()
            .revolve()
        )

    def _bore_r(self, z):
        """Inside radius of the chimney"""
        top_z = dim.mister_seat_z - 3
        t = (z - self.bottom_z) / (top_z - self.bottom_z)
        return self.chimney_bottom_r + t * (self.bore_top_r - self.chimney_bottom_r)

    def _chimney_bore(self):
        seat = dim.mister_seat_z
        return (
            cq.Workplane("XZ")
            .moveTo(0, self.bottom_z)
            .hLineTo(self.chimney_bottom_r)
            .lineTo(self.bore_top_r, seat - 3)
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
        """If it's overfilled, water runs down the chimney and into the terrarium
        before it can reach the mister. The slots are near the middle because the
        water level changes the least there when the terrarium is tilted."""
        slot = box(10, 7, 3.5, at=(self.head_r - 3, 0, dim.water_z))
        return [slot.rotate_z(a) for a in self.overflow_angles]

    def _fill_post(self):
        """The tank is full enough when the tip is covered. This isn't a mark on the
        wall because that would make it harder to print watertight."""
        z = self.bottom_z + 1
        return cone(4, 1.5, dim.fill_z - z, at=(0, 31, z))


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
        cap = cut_all(cap, [s.rotate_z(a) for s in slots for a in (0, 180)])
        # let water reach the overflow slots
        notch = box(8, 8, dim.water_z + 4 - self.z, at=(self.inner_r + 1, 0, 0))
        return cut_all(cap, [notch.rotate_z(a) for a in Tank.overflow_angles])
