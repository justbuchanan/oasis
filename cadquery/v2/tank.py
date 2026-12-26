import cadquery as cq

from hardware.fasteners import oring_12x3
from util import Part, box, cone, cut_all, cylinder, polar_array, union_all
from v2 import dims as dim
from v2.purchased import WickStar, mister_wick_z, ring


class Tank(Part):
    """Water tank that lifts out of the top of the lid.

    The mister sits on top of a chimney in the middle, above the water, and sprays
    down through it. Felt wicks bring water up to it, so there's never any water
    pressure on the disc.

    The top slopes in to a narrow neck, like an ink bottle. When the terrarium is
    tilted, the water moves up under the slope instead of over the edge. The neck is
    also what you lift it by.

    To help it print watertight, the walls have the same thickness everywhere below
    the waterline, the corners of the floor are sloped, and there are no holes or
    grooves below the waterline.

    Printed right side up, without supports.
    """

    chimney_bottom_r = 20
    # top of the chimney, inside and outside
    bore_top_r = 6.2
    head_r = 11.5
    # angles of the overflow slots, in between the wicks and bayonet lugs
    overflow_angles = (90, 270)

    def __init__(self):
        self.lower_r = dim.funnel_tip_r - dim.funnel_tip_th - dim.tank_gap
        self.upper_r = dim.funnel_r - dim.funnel_th - dim.tank_gap
        self.bottom_z = dim.tray_floor_z
        self.top_z = dim.tank_top_z
        # height where it starts to get wider, the same distance from the funnel
        inset = (dim.funnel_th + dim.tank_gap) * 2**0.5
        self.cone_z = self.lower_r - (dim.funnel_tip_r - dim.funnel_cone_z - inset)

    def _build(self):
        tank = union_all(self._bowl(), [self._chimney(), self._fill_post()])
        tank = tank.cut(self._chimney_bore())
        tank = tank.cut(oring_12x3(tol=0.1).translate((0, 0, dim.mister_seat_z + 0.2)))
        tank = union_all(tank, [*self._bayonet_lugs(), self._key()])
        return cut_all(tank, [*self._overflow(), self._wire_notch()])

    def _bowl(self):
        th = dim.tank_wall_th
        rise = self.upper_r - self.lower_r
        floor_z = self.bottom_z + dim.tank_floor_th
        corner = 3
        # the slope is the same thickness as the walls
        neck_r = dim.tank_neck_r
        neck_outer_r = neck_r + dim.tank_neck_th
        roof = dim.tank_roof_z + neck_outer_r
        inner_roof = roof - th * 2**0.5
        return (
            cq.Workplane("XZ")
            .moveTo(0, self.bottom_z)
            .hLineTo(self.lower_r)
            .vLineTo(self.cone_z)
            .line(rise, rise)
            .vLineTo(roof - self.upper_r)
            .lineTo(neck_outer_r, dim.tank_roof_z)
            .vLineTo(self.top_z)
            .hLineTo(neck_r)
            .vLineTo(inner_roof - neck_r)
            .lineTo(self.upper_r - th, inner_roof - self.upper_r + th)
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

    def roof_z(self, r):
        """Top of the slope at a distance from the middle"""
        return dim.tank_roof_z + dim.tank_neck_r + dim.tank_neck_th - r

    def _key(self):
        """Tab that fits between two ribs on the Cover's funnel"""
        # the bottom edge is parallel to the funnel
        flare = dim.funnel_r - dim.funnel_flare_z - (dim.funnel_th + 1) * 2**0.5
        r0, r1 = self.upper_r - 0.5, dim.funnel_top_r - 1.2
        w = dim.tank_key_w
        key = (
            cq.Workplane("XZ")
            .moveTo(r0, self.roof_z(r0) - 1)
            .vLineTo(r0 - flare)
            .lineTo(r1, r1 - flare)
            .vLineTo(self.top_z)
            .hLineTo(r0 - 8)
            .vLineTo(self.roof_z(r0 - 8) - 1)
            .close()
            .extrude(w / 2, both=True)
        )
        return key.rotate_z(dim.tank_key_angle)

    def _wire_notch(self):
        """Lets the mister's wires get out of the neck, underneath the Crown"""
        notch = box(12, 4, 4, at=(dim.tank_neck_r, 0, self.top_z - 2.2))
        return notch.rotate_z(dim.mister_dock_angle)

    def _fill_post(self):
        """The tank is full enough when the tip is covered. This isn't a mark on the
        wall because that would make it harder to print watertight. It's close to the
        chimney so that it can be seen through the neck."""
        z = self.bottom_z + 1
        return cone(4, 1.5, dim.fill_z - z, at=(0, 20.5, z))


class MistCap(Part):
    """Twist-lock cap that holds the mister and wicks on top of the Tank's
    chimney. It stops at a fixed height, so it can't be overtightened.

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
