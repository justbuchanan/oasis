import math

import cadquery as cq

import dimensions as v1
from hardware.led_optic import LedOptic
from hardware.sensor_board import SensorBoard
from printed.underplate import ledboard_clip
from util import Part, box, cone, cut_all, cylinder, polar_array, union_all
from v2 import dims as dim
from v2.purchased import polar, ring


class Tray(Part):
    """Holds all of the electronics: leds, mainboard and fan.

    Everything is wired up and can be tested before the Cover goes on.

    Printed right side up, without supports.
    """

    optic_wall_h = 2

    def _build(self):
        tray = self._pan()
        tray = self._add_well(tray)
        tray = self._add_led_mounts(tray)
        tray = self._add_fan_slot(tray)
        tray = self._add_exhaust(tray)
        tray = self._add_mainboard_mount(tray)
        tray = self._add_sensor_slot(tray)
        tray = self._add_cable_cleats(tray)
        return self._add_screw_posts(tray)

    def _pan(self):
        z = dim.tray_bottom_z
        inner_r = dim.tray_r - dim.tray_wall_th
        rim_z = dim.tray_flange_top_z - 1.2
        return (
            cq.Workplane("XZ")
            .moveTo(dim.well_hole_r, z)
            .hLineTo(dim.tray_r - 1)
            .line(1, 1)
            # the rim starts above the glass, so the Tray fits in narrower ones
            .vLineTo(rim_z - (dim.tray_flange_r - dim.tray_r))
            .lineTo(dim.tray_flange_r, rim_z)
            .vLineTo(dim.tray_flange_top_z)
            .hLineTo(inner_r)
            .vLineTo(dim.tray_floor_z)
            .hLineTo(dim.well_hole_r)
            .close()
            .revolve()
        )

    def _add_well(self, tray):
        """Bottom of the well that the Tank sits in. The LED board fits over it."""
        z = dim.tray_floor_z - 0.5
        well = ring(dim.well_outer_r, dim.well_inner_r, dim.well_top_z - z, (0, 0, z))
        # Grooves that let water out from under the tank. They drain about 25mL per
        # second, so that a spill can't fill the well and reach the LED board.
        x0, x1 = dim.well_hole_r - 1, dim.well_inner_r
        groove = box(x1 - x0, 12, 1, at=((x0 + x1) / 2, 0, dim.tray_floor_z - 1))
        return cut_all(tray.union(well), polar_array(groove, 8))

    def _add_led_mounts(self, tray):
        optic = LedOptic()
        z = dim.tray_floor_z
        wall = cylinder(optic.r + 2.4, self.optic_wall_h, at=(0, 0, z))
        pocket = optic.pocket().rotate_z(90).translate((0, 0, z))
        light_hole = cylinder(optic.r - 0.75, 10, at=(0, 0, dim.tray_bottom_z - 1))
        clip_angle = 7
        clip = ledboard_clip(clip_angle).rotate_z(-clip_angle / 2)
        clip = clip.translate((0, 0, z))
        for angle in dim.led_angles:

            def place(shape):
                return shape.translate((v1.ledboard_center_r, 0, 0)).rotate_z(angle)

            tray = union_all(tray, [place(wall), clip.rotate_z(angle)])
            tray = cut_all(tray, [place(pocket), place(light_hole)])
        return tray

    def _add_fan_slot(self, tray):
        """The fan slides in from the top, and the Cover keeps it from coming out. The
        duct behind it goes through the floor and into the Collar."""
        gap = 0.2
        z = dim.tray_floor_z
        x0, x1 = dim.fan_x - gap, dim.fan_x + dim.fan_h + gap
        side_y = dim.fan_size / 2 + gap
        th = dim.duct_th
        top_z = fan_top_z
        limit = cylinder(dim.tray_upper_r, 100, at=(0, 0, -50))
        # front of the fan, which only covers its corners
        lip_x, lip_w = x0 - th, 3
        body = box(30, 2 * (side_y + th), top_z - z, at=(lip_x + 15, 0, z))
        fan = box(x1 - x0, 2 * side_y, 100, at=((x0 + x1) / 2, 0, z))
        front = box(10, 2 * (side_y - lip_w), 100, at=(x0 - 4, 0, z))
        tray = tray.union(body.intersect(limit)).cut(fan).cut(front)
        # The duct leans back towards the fan at the top, so that it's closed there
        roof = dim.duct_outer_r - x1
        duct = (
            cq.Workplane("XZ")
            .moveTo(x1 - 1, dim.tray_bottom_z - 1)
            .hLineTo(dim.duct_outer_r)
            .vLineTo(top_z - 2 - roof)
            .lineTo(x1, top_z - 2)
            .hLineTo(x1 - 1)
            .close()
            .extrude(dim.duct_w / 2, both=True)
        )
        duct = duct.intersect(cylinder(dim.duct_outer_r, 100, at=(0, 0, -50)))
        # the fan stands on the floor
        floor = box(x1 - x0, 60, dim.tray_floor_th + 1, at=((x0 + x1) / 2, 0, z - 3))
        return tray.cut(duct.cut(floor))

    def _add_exhaust(self, tray):
        """Duct that carries humid air through the lid without letting it reach the
        electronics. A flap lies on the slanted opening and closes it when the fan is
        off."""
        w, th, x0 = dim.exhaust_w, dim.exhaust_wall_th, dim.exhaust_x
        z = dim.tray_floor_z
        top_z = dim.exhaust_top_z
        inner_r = dim.tray_r - dim.tray_wall_th

        def column(r, x, width, z0, z1):
            return box(40, width, z1 - z0, at=(x - 20, 0, z0)).intersect(
                cylinder(r, 100, at=(0, 0, -50))
            )

        duct = column(dim.tray_upper_r, x0 + th, w + 2 * th, z, top_z)
        (xa, za), (xb, zb) = dim.exhaust_slant
        slope = (za - zb) / (xa - xb)
        above_slant = (
            cq.Workplane("XZ")
            .moveTo(xa, top_z + 1)
            .lineTo(xa, za)
            .lineTo(xb - 10, zb - 10 * slope)
            .lineTo(xb - 10, top_z + 1)
            .close()
            .extrude(w, both=True)
        )
        tray = tray.union(duct.cut(above_slant))
        # the outer wall leans inwards, up to the bottom of the slanted opening
        lip_x = xb + 1.6
        slope_x = 1 / abs(slope)
        inside = (
            cq.Workplane("XZ")
            .moveTo(x0, z)
            .hLineTo(-dim.tray_r)
            # parallel to the slanted opening, so the wall is the same thickness
            .vLineTo(zb - (lip_x + dim.tray_r) / slope_x)
            .lineTo(lip_x, zb)
            .vLineTo(100)
            .hLineTo(x0)
            .close()
            .extrude(w / 2, both=True)
        )
        tray = tray.cut(inside.intersect(cylinder(inner_r, 200, at=(0, 0, -50))))
        # smaller at the bottom, so that it doesn't cut into the wall
        tray = tray.cut(column(inner_r - 0.8, x0, w, dim.tray_bottom_z - 1, z + 1))
        # posts for the flap's hinge pins, which drop in from the top
        hinge_x, hinge_z = dim.exhaust_hinge
        post_w = dim.exhaust_post_w
        post_y = w / 2 + th + post_w / 2 - 0.1
        post = box(5.4, post_w + 0.2, hinge_z + 2.4 - z, at=(hinge_x, 0, z))
        pin_r = dim.exhaust_pin_r + 0.25
        pin_slot = cylinder(pin_r, 20, at=(0, 0, -10)).rotate_x(90)
        pin_slot = pin_slot.union(box(2 * pin_r, 20, 10))
        post = post.cut(pin_slot.translate((hinge_x, 0, hinge_z)))
        tray = union_all(tray, [post.translate((0, y, 0)) for y in (post_y, -post_y)])
        # Condensation that runs down the inside of the Cover drains through these and
        # into the terrarium.
        drain = box(3, 5, 10, at=(dim.tray_flange_r - 0.4, 0, dim.cover_bottom_z - 3))
        return cut_all(
            tray, [drain.rotate_z(dim.exhaust_angle + a) for a in (-5, 0, 5)]
        )

    def _add_mainboard_mount(self, tray):
        """The mainboard's one screw hole is above the LED board, where there's no room
        for a post. Two screws next to the board hold down its edge instead, and a peg
        on the Cover goes into the hole. Push the board out against the two lips next to
        the usb port before tightening the screws."""
        z = dim.tray_floor_z
        top = dim.mainboard_z
        edge_x = -dim.mainboard_w / 2
        y0, y1 = mainboard_clamp_y
        # block that holds the left edge
        d = y1 - y0 + 5
        block = box(7.6, d, top + 1.3 - z, at=(edge_x - 1.6, (y0 + y1) / 2, z))
        # leaves room for the LED board
        block = block.cut(cylinder(v1.ledboard_outer_r + 1, 100, at=(0, 0, -50)))
        block = block.cut(box(20, 60, 10, at=(edge_x + 9.8, -60, top)))
        hole = cylinder(v1.m3_selftap_hole_r, 11, at=(0, 0, top - 9))
        holes = [hole.translate((mainboard_clamp_x, y, 0)) for y in (y0, y1)]
        # Posts under the rest of the board. These stay away from the antenna, which is
        # at the right edge.
        posts = [
            cylinder(3, top - z, at=(x, y, z)) for x, y in ((22, -72), (30, -81.5))
        ]
        board_r = v1.mainboard_arc_r
        w = dim.mainboard_stop_w
        r0, r1 = board_r - 4.5, board_r + 1.45
        stop = box(r1 - r0, w, top + 2.2 - z, at=((r0 + r1) / 2, 0, z))
        stop = stop.cut(cylinder(board_r + 0.2, 10, at=(0, 0, top)))
        # stays inside of the glass
        below_rim = ring(r1 + 5, dim.tray_r - 0.5, dim.cover_bottom_z - z, (0, 0, z))
        stop = stop.cut(below_rim)
        posts += [stop.rotate_z(a) for a in dim.mainboard_stop_angles]
        return cut_all(union_all(tray, [block, *posts]), holes)

    def _add_sensor_slot(self, tray):
        """The humidity sensor is in the Collar. Its cable's plug goes through this and
        straight onto the sensor's pins. The fit is close enough that it doesn't need
        to be sealed."""
        slot = box(*sensor_plug, 10, at=(0, sensor_pins_y, dim.tray_bottom_z - 1))
        return tray.cut(at_sensor(slot))

    def _add_cable_cleats(self, tray, angles=None):
        """Two pairs of posts to wrap extra cable around, next to the fan and under the
        mainboard. The tops are wider so that the cable stays on."""
        z = dim.tray_floor_z
        r, top_r, h = 2.5, 5, 18
        post = cylinder(r, h, at=(0, 0, z))
        top = cone(r, top_r, top_r - r, at=(0, 0, z + h - (top_r - r)))
        post = post.union(top).union(cylinder(top_r, 1.2, at=(0, 0, z + h)))
        posts = [post.translate(polar(80, a)) for a in angles or cleat_angles]
        return union_all(tray, posts)

    def _add_screw_posts(self, tray):
        z = dim.tray_floor_z
        # these go up into the Cover
        for angle in dim.stack_screw_angles:
            at = polar(dim.stack_screw_r, angle)
            post = cylinder(4.5, dim.stack_joint_z - z, at=(*at[:2], z))
            hole = cylinder(v1.m3_passthrough_hole_r, 60, at=(*at[:2], -30))
            tray = tray.union(post).cut(hole)
        # these hold the Collar
        for angle in dim.collar_screw_angles:
            at = polar(dim.stack_screw_r, angle)
            post = cylinder(4.2, 10, at=(*at[:2], z))
            hole = cylinder(v1.m3_selftap_hole_r, 10, at=(*at[:2], z - 3))
            tray = tray.union(post).cut(hole)
        return tray


fan_top_z = dim.tray_floor_z + dim.fan_size + 0.2

# posts for extra cable, in pairs
cleat_angles = (68, 84, 300, 315)

# Screws that hold down the left edge of the mainboard. Their heads overlap it by
# about 1mm.
mainboard_clamp_x = -dim.mainboard_w / 2 - 1.8
mainboard_clamp_y = (-70, -54.5)


class ExhaustFlap(Part):
    """Check valve for the exhaust. Its own weight holds it closed, so that humid air
    can't leave and the lid's warm air can't pull it up through the fan.

    Printed flat, two layers thick. The hinge is on the x axis.
    """

    th = 0.4
    w = dim.exhaust_w + 2

    def _build(self):
        (x0, z0), (x1, z1) = dim.exhaust_slant
        hinge_x, hinge_z = dim.exhaust_hinge
        length = math.hypot(x1 - hinge_x, z1 - hinge_z) - 0.8
        plate = box(self.w, length, self.th, at=(0, length / 2, 0))
        # the corners are cut off so that they don't touch the Cover
        plate = plate.edges("|Z and >Y").chamfer(5)
        r = dim.exhaust_pin_r
        pin_l = dim.exhaust_w + 2 * (dim.exhaust_wall_th + dim.exhaust_post_w) - 0.6
        pin = cylinder(r, pin_l, at=(0, 0, -pin_l / 2)).rotate_y(90)
        return plate.union(pin.translate((0, 0, r)))

    def closed(self):
        """In its place in the lid, resting on the slanted opening"""
        (x0, z0), (x1, z1) = dim.exhaust_slant
        angle = math.degrees(math.atan2(x0 - x1, z0 - z1))
        flap = self.shape.translate((0, 0, -dim.exhaust_pin_r))
        # +y becomes down, and the bottom faces the opening
        flap = flap.rotate_x(-90).rotate_z(90).rotate_y(angle)
        return flap.translate((dim.exhaust_hinge[0], 0, dim.exhaust_hinge[1]))


# size of a 4-pin 2.54mm (dupont) plug, with a bit of room to spare
sensor_plug = (10.6, 3)
# distance from the middle of the sensor's board to its pins
sensor_pins_y = 5


def at_sensor(shape):
    """Move from the middle of the sensor board to its place in the lid. The x axis
    points away from the middle of the lid."""
    return shape.translate((dim.sensor_r, 0, 0)).rotate_z(dim.sensor_angle)


class SensorSpacer(Part):
    """Holds down the humidity sensor. It's trapped between the sensor and the Tray, so
    it doesn't need any screws. z=0 is the bottom."""

    def _build(self):
        board = SensorBoard()
        x, y = board.y - 0.1, board.x - 3.8
        h = dim.tray_bottom_z - sensor_z - board.th - 0.1
        spacer = box(x, y, h).cut(box(x - 2.4, y - 2.4, h))
        # only covers the side of the board without the pins
        return spacer.translate((0, -(board.x - y) / 2 + 0.1, 0))


# bottom of the sensor's circuit board. The sensor hangs below it.
sensor_z = dim.collar_bottom_z + 3
