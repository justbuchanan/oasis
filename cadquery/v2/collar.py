import cadquery as cq

import dimensions as v1
from hardware.sensor_board import SensorBoard
from util import Part, box, cut_all, cylinder, union_all, wedge
from v2 import dims as dim
from v2.purchased import polar, ring
from v2.tray import at_sensor, sensor_z


class Collar(Part):
    """Ring on the underside of the lid.

    - centers the lid in the glass, using rubber bumpers
    - feet for setting down the lid: nothing else sticks out as far
    - nozzle for the fan, with a flap that keeps humid air out when it's off
    - holds the humidity sensor, as far as possible from the heat of the leds

    This is the only part of the lid that depends on the size of the glass.

    Printed with the bottom face down, without supports.
    """

    th = 2.4
    tab_th = 3
    bumper_angles = (70, 180, 290)
    bumper_w = 30

    def _build(self):
        z = dim.collar_bottom_z
        h = dim.tray_bottom_z - z
        collar = ring(dim.collar_r, dim.collar_r - self.th, h, at=(0, 0, z))
        collar = self._add_tabs(collar)
        collar = self._add_nozzle(collar)
        collar = self._add_sensor_pocket(collar)
        return self._add_bumper_grooves(collar)

    def _add_bumper_grooves(self, collar):
        z = dim.collar_bottom_z + 4
        groove = ring(dim.collar_r + 5, dim.collar_r - 1, 6.4, at=(0, 0, z))
        # the ends of the cord get tucked through these, so it can't fall off
        hole = box(10, 6.2, 6.4, at=(dim.collar_r - 1, 0, z))
        cuts = []
        for a in self.bumper_angles:
            sector = wedge(120, 50, self.bumper_w + 1, at=(0, 0, -50))
            sector = sector.rotate_z(a - (self.bumper_w + 1) / 2)
            cuts.append(groove.intersect(sector))
            cuts += [hole.rotate_z(a + s * self.bumper_w / 2) for s in (1, -1)]
        return cut_all(collar, cuts)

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

    def _add_nozzle(self, collar):
        """Turns the air from the fan towards the middle of the terrarium."""
        top, bottom = dim.tray_bottom_z, dim.collar_bottom_z
        x0, x1 = nozzle_x, dim.duct_x[1] + 0.2
        w = nozzle_w
        th = 1.6
        limit = cylinder(dim.collar_r, 60, at=(0, 0, -40))
        body = box(
            x1 - x0 + th, w + 2 * th, top - bottom, at=((x0 + x1 + th) / 2, 0, bottom)
        )
        air = (
            cq.Workplane("XZ")
            .moveTo(x0 + 1.6, bottom + th)
            .lineTo(x1 - 6, bottom + th)
            .lineTo(x1, bottom + th + 6)
            .vLineTo(top)
            .lineTo(dim.duct_x[0], top)
            .lineTo(dim.duct_x[0], top - 1.4)
            .close()
            .extrude(w / 2, both=True)
        )
        window_z = bottom + th + 0.8
        window = box(16, w - 4, top - 1.4 - window_z, at=(x0, 0, window_z))
        # posts in the middle, so that the top is easier to print
        window = window.cut(box(16, 1.2, 20, at=(x0, 8, window_z)))
        window = window.cut(box(16, 1.2, 20, at=(x0, -8, window_z)))

        def in_front_of_face(gap):
            """Everything on the side of the tilted face that the flap hangs on"""
            return (
                cq.Workplane("XZ")
                .moveTo(x0 - 5, bottom - 1)
                .lineTo(x0 - gap, bottom - 1)
                .lineTo(x0 + nozzle_tilt - gap, top)
                .hLineTo(x0 - 5)
                .close()
                .extrude(w, both=True)
            )

        # The flap touches these narrow ribs instead of the whole face, so that a film
        # of water can't hold it shut.
        flat = in_front_of_face(0)
        ribs = [
            box(20, 0.8, top - bottom, at=(x0, y, bottom))
            for y in (w / 2 - 1, 8, -8, 1 - w / 2)
        ]
        ribs = [
            r.intersect(flat)
            .cut(in_front_of_face(nozzle_rib_h))
            .cut(box(40, w, 3, at=(x0, 0, top - 2)))
            for r in ribs
        ]
        # The top of the flap is folded over and clamped underneath the Tray
        clamp = box(4, w - 1, 0.2, at=(dim.duct_x[0] - 2.4, 0, top - 0.2))
        # drains condensation
        drains = [
            cylinder(1.5, 10, at=(x0 + 3.6, y, bottom - 1)) for y in (w / 4, -w / 4)
        ]
        nozzle = body.cut(air).cut(flat)
        nozzle = cut_all(union_all(nozzle, ribs), [window, clamp, *drains])
        return collar.cut(air.intersect(limit)).union(nozzle.intersect(limit))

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


# inner side of the nozzle
nozzle_x = 67.3
nozzle_w = 48
# how far the face with the opening leans over
nozzle_tilt = 1.8
nozzle_rib_h = 0.4


class Bumpers(Part):
    """Foam or silicone cord. Pick a thickness that fits the glass snugly.

    The ends that get tucked into the Collar aren't shown."""

    def _build(self):
        r = 2.9
        z = dim.collar_bottom_z + 7.2
        w = Collar.bumper_w
        cord = (
            cq.Workplane("XZ").moveTo(dim.collar_r + 1.4, z).circle(r).revolve(w)
        ).rotate_z(-w / 2)
        cords = [cord.rotate_z(a) for a in Collar.bumper_angles]
        return cords[0].add(cords[1]).add(cords[2])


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
