import math

import cadquery as cq

import dimensions as v1
from hardware.sensor_board import SensorBoard
from util import Part, box, cone, cut_all, cylinder, union_all
from v2 import dims as dim
from v2.purchased import polar, ring
from v2.tray import at_sensor, sensor_z


class Collar(Part):
    """Ring on the underside of the lid.

    - keeps the lid from sliding off of the glass
    - feet for setting down the lid: nothing else sticks out as far
    - aims the fan's air at the glass, in four small jets
    - holds the humidity sensor, as far as possible from the heat of the leds

    Printed upside down, without supports.
    """

    th = 2.4
    tab_th = 3

    def _build(self):
        z = dim.collar_bottom_z
        h = dim.tray_bottom_z - z
        collar = cylinder(dim.collar_r, h, at=(0, 0, z)).edges("<Z").chamfer(1.4)
        collar = collar.cut(cylinder(dim.collar_r - self.th, h, at=(0, 0, z)))
        collar = self._add_tabs(collar)
        collar = self._add_jets(collar)
        return self._add_sensor_pocket(collar)

    def _add_tabs(self, collar):
        top = dim.tray_bottom_z
        h = top - dim.collar_bottom_z
        limit = cylinder(dim.collar_r, 60, at=(0, 0, -40))
        for angle in dim.collar_screw_angles:
            at = polar(dim.stack_screw_r, angle)
            tab = cylinder(5.6, h, at=(*at[:2], dim.collar_bottom_z))
            head = cylinder(3.3, h - self.tab_th, at=(*at[:2], dim.collar_bottom_z))
            hole = cylinder(v1.m3_passthrough_hole_r, 40, at=(*at[:2], -40))
            collar = collar.union(tab.intersect(limit)).cut(head).cut(hole)
        # room for the screws that hold the Tray to the Cover
        head = cylinder(3.4, 40, at=(dim.stack_screw_r, 0, -40))
        return cut_all(collar, [head.rotate_z(a) for a in dim.stack_screw_angles])

    def _add_jets(self, collar):
        """The fan blows into a small chamber, and the air leaves through four holes.

        They're small, so the air is fast enough to pull the air inside of the glass
        along with it. That stirs about 15 times more air than the fan adds. The holes
        point down along the glass and towards the front, so that the air swirls and
        clears the fog there first.
        """
        top, bottom = dim.tray_bottom_z, dim.collar_bottom_z
        x0, x1 = 73, 87
        w = 40
        th = 1.6
        limit = cylinder(dim.collar_r, 60, at=(0, 0, -40))
        y0, y1 = -w / 2 - th, jets[-1][0] + 16
        body = box(x1 - x0 + 2 * th, y1 - y0, top - bottom)
        body = body.translate(((x0 + x1) / 2, (y0 + y1) / 2, bottom))
        chamber = box(x1 - x0, w, 20, at=((x0 + x1) / 2, 0, jet_z))
        holes = []
        for y, forward in jets:
            hole = cylinder(jet_r, 40, at=(0, 0, -30))
            # rotate_x tilts the bottom towards +y, and rotate_y towards +x
            hole = hole.rotate_x(forward).rotate_y(-jet_outward)
            hole = hole.intersect(box(100, 100, 30, at=(0, 0, -29)))
            holes.append(hole.translate((jet_x, y, jet_z)))
        body = body.intersect(limit)
        return cut_all(collar.union(body), [chamber.intersect(limit), *holes])

    def _add_sensor_pocket(self, collar):
        """The sensor drops in from the top, with its pins pointing up. It's recessed so
        it can't be bumped."""
        board = SensorBoard()
        # the short side of the board is radial
        x, y = board.y + 0.4, board.x + 0.4
        z = dim.collar_bottom_z
        h = dim.tray_bottom_z - z
        # reaches out to the ring
        pocket = box(x + 3.2 + 4, y + 3.2, h, at=(2, 0, z))
        pocket = pocket.cut(box(x, y, 20, at=(0, 0, sensor_z)))
        pocket = pocket.cut(box(x - 1.6, y - 1.6, 20, at=(0, 0, z - 1)))
        limit = cylinder(dim.collar_r - 1, 60, at=(0, 0, -40))
        return collar.union(at_sensor(pocket).intersect(limit))


# Air jets: (y position, how far it's tilted towards the front)
jets = ((-13, 0), (-4, 20), (5, 38), (14, 50))
jet_r = 2.5
jet_x = 79.5
# floor of the chamber, where the holes start
jet_z = -16
# how far they're tilted towards the glass
jet_outward = 10


class FalseBottomBase(Part):
    """Bottom half of the optional false bottom. It's an open frame with posts that hold
    up the FalseBottomGrate. Fill the space around the posts with charcoal.

    z=0 is the bottom. Printed right side up, without supports.
    """

    # fits through the smallest glass
    r = 90
    # height of the posts. The grate's sockets sit on top of them, so there's 5mm more
    # space than this.
    h = 20
    th = 2.4
    post_r = 4.5
    pin_r = 2.5
    pin_h = 4
    pitch = 45
    # outside radius of a 1/4" tube
    tube_r = v1.INCH / 8
    tube_at = (0, -78)

    @classmethod
    def posts(cls):
        """Middle of each post, in a triangular grid with columns along y"""
        inner = [polar(cls.pitch, a)[:2] for a in range(30, 360, 60)]
        outer = [polar(cls.pitch * 3**0.5, a)[:2] for a in range(0, 360, 60)]
        return [(0, 0), *inner, *outer]

    def _build(self):
        frame = ring(self.r, self.r - 5, self.th)
        frame = frame.union(ring(self.pitch + 3, self.pitch - 3, self.th))
        bars = [box(2 * self.r - 4, 6, self.th).rotate_z(a) for a in (0, 60, 120)]
        # wider at the bottom, for strength
        post = cylinder(self.post_r, self.h)
        post = post.union(cylinder(self.post_r + 3, self.th))
        post = post.union(cone(self.post_r + 3, self.post_r, 3, at=(0, 0, self.th)))
        post = post.union(cylinder(self.pin_r, self.h + self.pin_h - 1))
        tip = cone(self.pin_r, self.pin_r - 0.8, 1, at=(0, 0, self.h + self.pin_h - 1))
        post = post.union(tip)
        frame = union_all(frame, [*bars, *[post.translate(p) for p in self.posts()]])
        return frame


class FalseBottomGrate(Part):
    """Top half of the optional false bottom. The soil goes on this. Put a piece of mesh
    or some moss on it first. It pushes onto the posts of the FalseBottomBase.

    z=0 is the bottom of the sockets, which sit on the posts. Printed upside down,
    without supports.
    """

    th = 2.4
    socket_h = 5

    def _build(self):
        base = FalseBottomBase
        z = self.socket_h
        plate = cylinder(base.r, self.th, at=(0, 0, z))
        columns = sorted({round(x, 1) for x, _ in base.posts()})
        # ribs in between the posts
        for x in columns:
            length = 2 * (base.r**2 - x * x) ** 0.5 - 4
            plate = plate.union(box(2, length, 4, at=(x, 0, z - 4)))
        socket = cylinder(base.post_r + 0.9, z + 0.5)
        plate = union_all(plate, [socket.translate(p) for p in base.posts()])
        hole = cylinder(base.pin_r + 0.25, z)
        plate = cut_all(plate, [hole.translate(p) for p in base.posts()])
        plate = cut_all(plate, self._slots(columns))
        # a tube goes through here to draw out water
        tube = cylinder(base.tube_r + 0.4, 30, at=(*base.tube_at, -15))
        return plate.cut(tube)

    def _slots(self, columns):
        base = FalseBottomBase
        length, w = 14, 2
        slots = []
        for i in range(-16, 17):
            x = i * 5.2
            if any(abs(x - c) < 2.2 for c in columns):
                continue
            for j in range(-5, 6):
                y = j * 17
                edge = math.hypot(abs(x) + w / 2, abs(y) + length / 2)
                centers = [*base.posts(), base.tube_at]
                blocked = any(
                    abs(x - px) < 7.4 and abs(y - py) < length / 2 + 6.4
                    for px, py in centers
                )
                if edge < base.r - 3 and not blocked:
                    slots.append(box(w, length, 20, at=(x, y, -10)))
        return slots


class Base(Part):
    """Optional ring that the glass stands in. Protects the glass and table, and
    holds the power cord. The glass is watertight, so this doesn't need to be.

    To fit on a 210mm wide printer, turn it so that the cord clip is in a corner.

    z=0 is the bottom.
    """

    outer_r = 103.9
    h = 18
    floor_th = 3

    def _build(self):
        inner_r = dim.glass_max_outer_r + 0.2
        base = (
            cq.Workplane("XZ")
            .moveTo(72, 0)
            .hLineTo(self.outer_r - 1.5)
            .line(1.5, 1.5)
            .vLineTo(self.h - 1)
            .line(-1, 1)
            .hLineTo(inner_r)
            .vLineTo(self.floor_th)
            .hLineTo(72)
            .close()
            .revolve()
        )
        # slot that the power cord snaps into
        clip = box(9, 9, self.h, at=(0, -self.outer_r - 2, 0)).edges("|Z").fillet(2)
        cord = cylinder(2, self.h, at=(0, -self.outer_r - 3, 0))
        opening = box(3, 8, self.h, at=(0, -self.outer_r - 7, 0))
        return base.union(clip.cut(cylinder(inner_r, 50))).cut(cord).cut(opening)
