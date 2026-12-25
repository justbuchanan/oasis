import cadquery as cq

import dimensions as v1
from util import Part, box, cut_all, cylinder, wedge
from v2 import dims as dim
from v2.purchased import polar, ring


class Collar(Part):
    """Ring on the underside of the lid.

    - centers the lid in the glass, using rubber bumpers
    - feet for setting down the lid: nothing else sticks out as far
    - nozzle for the fan, with a flap that keeps humid air out when it's off

    This is the only part of the lid that depends on the size of the glass.

    Printed with the bottom face down, without supports.
    """

    th = 2.4
    tab_th = 3
    bumper_angles = (0, 120, 240)
    bumper_w = 30

    def _build(self):
        z = dim.collar_bottom_z
        h = dim.tray_bottom_z - z
        collar = ring(dim.collar_r, dim.collar_r - self.th, h, at=(0, 0, z))
        collar = self._add_tabs(collar)
        collar = self._add_nozzle(collar)
        # grooves for the bumpers
        groove = ring(dim.collar_r + 5, dim.collar_r - 1, 6.4, at=(0, 0, z + 4))
        for a in self.bumper_angles:
            sector = wedge(120, 50, self.bumper_w + 1, at=(0, 0, -50))
            sector = sector.rotate_z(a - (self.bumper_w + 1) / 2)
            collar = collar.cut(groove.intersect(sector))
        # room for the exhaust air to get out from under the lid
        gap = box(20, 11, 7, at=(dim.collar_r, 0, z + h - 7))
        return cut_all(collar, [gap.rotate_z(a) for a in dim.exhaust_angles])

    def _add_tabs(self, collar):
        top = dim.tray_bottom_z
        h = top - dim.collar_bottom_z
        limit = cylinder(dim.collar_r, 60, at=(0, 0, -40))
        for angle in dim.stack_screw_angles:
            at = polar(dim.stack_screw_r, angle)
            tab = cylinder(5.6, h, at=(*at[:2], dim.collar_bottom_z))
            head = cylinder(3.3, h - self.tab_th, at=(*at[:2], dim.collar_bottom_z))
            hole = cylinder(v1.m3_passthrough_hole_r, 40, at=(*at[:2], -40))
            collar = collar.union(tab.intersect(limit)).cut(head).cut(hole)
        return collar

    def _add_nozzle(self, collar):
        """Turns the air from the fan towards the middle of the terrarium."""
        top, bottom = dim.tray_bottom_z, dim.collar_bottom_z
        x0, x1 = nozzle_x, dim.duct_x[1] + 0.2
        w = dim.duct_w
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
            .lineTo(x0 + 3.4, top)
            .close()
            .extrude(w / 2, both=True)
        )
        window = box(10, w - 4, 8.8, at=(x0, 0, bottom + th + 0.8))
        # the flap hangs against this slightly tilted face
        face = (
            cq.Workplane("XZ")
            .moveTo(x0 - 5, bottom - 1)
            .lineTo(x0, bottom - 1)
            .lineTo(x0 + 1.8, top)
            .hLineTo(x0 - 5)
            .close()
            .extrude(w, both=True)
        )
        return collar.union(body.intersect(limit)).cut(air).cut(window).cut(face)


# inner side of the nozzle
nozzle_x = 69.8


class Bumpers(Part):
    """Foam or silicone cord. Pick a thickness that fits the glass snugly."""

    def _build(self):
        r = 2.9
        z = dim.collar_bottom_z + 7.2
        w = Collar.bumper_w
        cord = (
            cq.Workplane("XZ").moveTo(dim.collar_r + 1.4, z).circle(r).revolve(w)
        ).rotate_z(-w / 2)
        a = [cord.rotate_z(a) for a in Collar.bumper_angles]
        return a[0].add(a[1]).add(a[2])


class Base(Part):
    """Optional ring that the glass stands in. Protects the glass and table, and
    holds the power cord. The glass is watertight, so this doesn't need to be.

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
