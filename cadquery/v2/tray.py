import cadquery as cq

import dimensions as v1
from hardware.led_optic import LedOptic
from hardware.sensor_board import SensorBoard
from printed.underplate import ledboard_clip
from util import Part, box, cone, cut_all, cylinder, polar_array, union_all
from v2 import dims as dim
from v2.purchased import Fan4010, polar, ring


class Tray(Part):
    """Holds all of the electronics: leds, mainboard and fan.

    Everything is wired up and can be tested before the Cover goes on. The LED board
    goes in at an angle, with one side underneath the fan's duct.

    Printed right side up, without supports.
    """

    optic_wall_h = 2

    def _build(self):
        tray = self._pan()
        tray = self._add_well(tray)
        tray = self._add_led_mounts(tray)
        tray = self._add_duct(tray)
        tray = self._add_exhaust(tray)
        tray = self._add_mainboard_mount(tray)
        tray = self._add_sensor_slot(tray)
        tray = self._add_cable_ties(tray)
        return self._add_screw_posts(tray)

    def _pan(self):
        z = dim.tray_bottom_z
        inner_r = dim.tray_r - dim.tray_wall_th
        return (
            cq.Workplane("XZ")
            .moveTo(dim.well_hole_r, z)
            .hLineTo(dim.tray_r)
            .vLineTo(dim.cover_bottom_z - (dim.tray_flange_r - dim.tray_r))
            .lineTo(dim.tray_flange_r, dim.cover_bottom_z)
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
        # grooves that let water out from under the tank
        x0, x1 = dim.well_hole_r - 1, dim.well_inner_r
        groove = box(x1 - x0, 5, 1, at=((x0 + x1) / 2, 0, dim.tray_floor_z - 1))
        return cut_all(
            tray.union(well), [g.rotate_z(45) for g in polar_array(groove, 4)]
        )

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

    def _duct(self, grow):
        """Straight slot through the floor that widens into a square for the fan."""
        x0, x1 = dim.duct_x
        slot_x, slot_w = x1 - x0 + 2 * grow, dim.duct_w + 2 * grow
        cx = (x0 + x1) / 2
        z0 = dim.tray_bottom_z if grow else dim.tray_bottom_z - 1
        z1 = 4
        size = Fan4010.size - 2 * duct_rim + 2 * (duct_rim if grow else 0)
        corner = 3.5 if grow else 9
        lower = box(slot_x, slot_w, z1 - z0, at=(cx, 0, z0))
        loft = (
            cq.Workplane("XY", origin=(cx, 0, z1))
            .rounded_rect(slot_x, slot_w, 1.5)
            .workplane(offset=dim.fan_z - z1 - 2)
            .center(dim.fan_x - cx, 0)
            .rounded_rect(size, size, corner)
            .loft(ruled=True)
        )
        rim = (
            cq.Workplane("XY", origin=(dim.fan_x, 0, dim.fan_z - 2))
            .rounded_rect(size, size, corner)
            .extrude(2 if grow else 3)
        )
        return lower.union(loft).union(rim)

    def _add_duct(self, tray):
        limit = cylinder(dim.tray_flange_r, 80, at=(0, 0, dim.tray_bottom_z))
        outside = self._duct(dim.duct_th).intersect(limit)
        tray = tray.union(outside).cut(self._duct(0))
        # screws for the fan
        p = Fan4010.screw_pitch / 2
        # tapered, so that the LED board can get past
        boss = cone(1, 3.4, 4, at=(0, 0, dim.fan_z - 7))
        boss = boss.union(cylinder(3.4, 3, at=(0, 0, dim.fan_z - 3)))
        hole = cylinder(v1.m3_selftap_hole_r, 6, at=(0, 0, dim.fan_z - 6))
        spots = [(dim.fan_x + x, y) for x in (p, -p) for y in (p, -p)]
        tray = union_all(tray, [boss.translate(s).intersect(limit) for s in spots])
        return cut_all(tray, [hole.translate(s) for s in spots])

    def _add_exhaust(self, tray):
        """Duct that carries humid air through the lid without letting it reach the
        electronics. A flap lies on the slanted opening and closes it when the fan is
        off."""
        w, th, x0 = dim.exhaust_w, dim.exhaust_wall_th, dim.exhaust_x
        z = dim.tray_floor_z
        top_z = exhaust_peg_z + 2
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
        tray = tray.cut(column(inner_r, x0, w, z, 100))
        # smaller at the bottom, so that it doesn't cut into the wall
        tray = tray.cut(column(inner_r - 0.8, x0, w, dim.tray_bottom_z - 1, z + 1))
        # the flap hangs from these
        peg = cylinder(1.1, 4.2).rotate_y(-65).translate((x0 + 0.6, 0, exhaust_peg_z))
        tray = union_all(tray, [peg.translate((0, y, 0)) for y in exhaust_peg_y])
        # Condensation that runs down the inside of the Cover drains through these and
        # into the terrarium.
        drain = box(3, 5, 10, at=(dim.tray_flange_r - 0.4, 0, dim.cover_bottom_z - 3))
        return cut_all(
            tray, [drain.rotate_z(dim.exhaust_angle + a) for a in (-9, 0, 9)]
        )

    def _add_mainboard_mount(self, tray):
        """The mainboard's one screw hole is above the LED board, where there's no room
        for a post. Two screws next to the board hold down its edge instead, and a peg
        on the Cover goes into the hole."""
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
            cylinder(3, top - z, at=(x, y, z))
            for x, y in ((-30, -81.5), (22, -72), (30, -81.5))
        ]
        return cut_all(union_all(tray, [block, *posts]), holes)

    def _add_sensor_slot(self, tray):
        """The humidity sensor is in the Collar. Its cable's plug goes through this and
        straight onto the sensor's pins. The fit is close enough that it doesn't need
        to be sealed."""
        slot = box(*sensor_plug, 10, at=(0, sensor_pins_y, dim.tray_bottom_z - 1))
        return tray.cut(at_sensor(slot))

    def _add_cable_ties(self, tray):
        """Loops for zip ties, to hold extra cable away from the fan."""
        z = dim.tray_floor_z
        loop = box(5, 10, 6, at=(80, 0, z)).cut(box(10, 5, 3, at=(80, 0, z + 1)))
        return union_all(tray, [loop.rotate_z(a) for a in (78, 305)])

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


# width of the frame around the opening that the fan sits on
duct_rim = 1.6

# pegs that hold up the exhaust's flap
exhaust_peg_z = 43.4
exhaust_peg_y = (-18, 18)

# Screws that hold down the left edge of the mainboard. Their heads overlap it by
# about 1mm.
mainboard_clamp_x = -dim.mainboard_w / 2 - 1.8
mainboard_clamp_y = (-70, -54.5)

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
