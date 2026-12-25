import cadquery as cq

import dimensions as v1
from hardware.led_optic import LedOptic
from hardware.sensor_board import SensorBoard
from printed.underplate import ledboard_clip
from util import Part, box, cut_all, cylinder, polar_array, union_all
from v2 import dims as dim
from v2.purchased import Fan4010, polar


class Tray(Part):
    """Holds all of the electronics: leds, mainboard, fan, and humidity sensor.

    Everything is wired up and can be tested before the Cover goes on.

    Printed right side up, without supports.
    """

    optic_wall_h = 2

    def _build(self):
        tray = self._pan()
        tray = self._add_well(tray)
        tray = self._add_led_mounts(tray)
        tray = self._add_duct(tray)
        tray = self._add_mainboard_mount(tray)
        tray = self._add_sensor_pocket(tray)
        return self._add_screw_posts(tray)

    def _pan(self):
        z = dim.tray_bottom_z
        inner_r = dim.tray_r - dim.tray_wall_th
        flange_r = dim.cover_bore_r - 0.4
        flange_z = dim.cover_bottom_z
        return (
            cq.Workplane("XZ")
            .moveTo(dim.well_hole_r, z)
            .hLineTo(dim.tray_r)
            .vLineTo(flange_z - 1.4)
            .line(1.4, 1.4)
            .hLineTo(flange_r)
            .vLineTo(flange_z + 3)
            .hLineTo(inner_r)
            .vLineTo(dim.tray_floor_z)
            .hLineTo(dim.well_hole_r)
            .close()
            .revolve()
        )

    def _add_well(self, tray):
        """Waterproof sleeve. Any leaks drip into the terrarium instead of onto the
        electronics."""
        lower, upper = dim.well_lower_r, dim.well_upper_r
        cone_h = upper - lower
        th = dim.well_th
        flare = dim.well_flare
        well = (
            cq.Workplane("XZ")
            .moveTo(lower - th, dim.tray_floor_z - 0.5)
            .hLineTo(lower)
            .vLineTo(dim.well_cone_z)
            .line(cone_h, cone_h)
            .vLineTo(dim.well_top_z - flare)
            .line(flare, flare)
            .hLine(-th)
            .line(-flare, -flare)
            .vLineTo(dim.well_cone_z + cone_h + th * 0.4)
            .line(-cone_h, -cone_h)
            .close()
            .revolve()
        )
        tray = tray.union(well)
        # grooves that let water out from under the tank
        groove = box(12, 5, 1, at=(dim.well_lower_r - 5, 0, dim.tray_floor_z - 1))
        tray = cut_all(tray, [g.rotate_z(45) for g in polar_array(groove, 4)])
        # notch for the mister's wires
        wire = box(7, 14, 6, at=(0, -dim.well_upper_r - 2, dim.well_top_z - 6))
        return tray.cut(wire.rotate_z(dim.mister_wire_angle - 270))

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
        outside = self._duct(dim.duct_th).intersect(
            cylinder(dim.cover_bore_r - 0.4, 80, at=(0, 0, dim.tray_bottom_z))
        )
        tray = tray.union(outside).cut(self._duct(0))
        # screws for the fan
        p = Fan4010.screw_pitch / 2
        boss = cylinder(3.4, 6, at=(0, 0, dim.fan_z - 6))
        hole = cylinder(v1.m3_selftap_hole_r, 6, at=(0, 0, dim.fan_z - 6))
        spots = [(dim.fan_x + x, y) for x in (p, -p) for y in (p, -p)]
        limit = cylinder(dim.cover_bore_r - 0.4, 80, at=(0, 0, -20))
        tray = union_all(tray, [boss.translate(s).intersect(limit) for s in spots])
        return cut_all(tray, [hole.translate(s) for s in spots])

    def _add_mainboard_mount(self, tray):
        top = dim.mainboard_z
        y = dim.mainboard_hole_y
        # bracket that reaches over the ledboard from the well
        arm = (
            cq.Workplane("YZ")
            .moveTo(-dim.well_upper_r + 1, top)
            .lineTo(y - 4, top)
            .vLine(-3)
            .lineTo(-dim.well_upper_r + 1, top - 3 - (-dim.well_upper_r + 1 - y + 4))
            .close()
            .extrude(4.5, both=True)
        )
        tray = tray.union(arm)
        hole = cylinder(v1.m3_selftap_hole_r, 9, at=(0, y, top - 7))
        # posts that hold up the sides, and keep the board from turning
        side_x = dim.mainboard_w / 2
        post_h = top + v1.mainboard_th - dim.tray_floor_z
        posts = [
            cylinder(3.6, post_h, at=(x, -70, dim.tray_floor_z))
            for x in (-side_x, side_x)
        ]
        board = box(dim.mainboard_w + 0.6, 20, 10, at=(0, -70, top))
        return union_all(tray, [post.cut(board) for post in posts]).cut(hole)

    def _add_sensor_pocket(self, tray):
        """The sensor sits inside of the tray, behind a grille, so there's nothing
        sticking out to break. A SensorCap seals it off from the electronics."""

        def place(shape):
            return shape.translate((dim.sensor_r, 0, 0)).rotate_z(dim.sensor_angle)

        board = SensorBoard()
        # the short side of the board is radial
        x, y = board.y + 0.4, board.x + 0.4
        z = dim.tray_floor_z
        walls = box(x + 3.2, y + 3.2, sensor_pocket_h, at=(0, 0, z))
        walls = walls.cut(box(x, y, 20, at=(0, 0, z + sensor_ledge_h)))
        walls = walls.cut(box(x - 1.6, y - 1.6, 20, at=(0, 0, z)))
        ears = [
            cylinder(3.2, sensor_pocket_h, at=(0, s * sensor_screw_y, z))
            for s in (1, -1)
        ]
        holes = [
            cylinder(1.1, sensor_pocket_h - 1, at=(0, s * sensor_screw_y, z + 1))
            for s in (1, -1)
        ]
        tray = tray.union(place(walls))
        tray = union_all(tray, [place(e) for e in ears])
        grille = [
            box(1.6, y - 3, 6, at=((i - 1.5) * 2.5, 0, dim.tray_bottom_z - 1))
            for i in range(4)
        ]
        return cut_all(tray, [place(s) for s in holes + grille])

    def _add_screw_posts(self, tray):
        z = dim.tray_floor_z
        for angle in dim.stack_screw_angles:
            at = polar(dim.stack_screw_r, angle)
            post = cylinder(4.5, dim.stack_joint_z - z, at=(*at[:2], z))
            hole = cylinder(v1.m3_passthrough_hole_r, 60, at=(*at[:2], -30))
            tray = tray.union(post).cut(hole)
        return tray


# width of the frame around the opening that the fan sits on
duct_rim = 1.6

sensor_pocket_h = 6
sensor_ledge_h = 1.5
sensor_screw_y = 10.5


class SensorCap(Part):
    """Closes off the sensor's pocket. z=0 is the bottom."""

    def _build(self):
        board = SensorBoard()
        cap = cq.Workplane("XY").rounded_rect(board.y + 3.6, 27.4, 3).extrude(2)
        cap = cap.union(box(board.y - 0.4, board.x - 0.4, 7.5, at=(0, 0, 0)))
        # room for the header pins and connector
        cap = cap.cut(box(board.y - 2.8, board.x - 2.8, 6.3, at=(0, 0, -0.01)))
        slot = box(8.4, 3.2, 20, at=(0, board.x / 2 - 2.2, 0))
        holes = [cylinder(1.3, 5, at=(0, s * sensor_screw_y, 0)) for s in (1, -1)]
        return cut_all(cap, [slot, *holes])
