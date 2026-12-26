"""Purchased parts that are new in v2."""

import math

import cadquery as cq

from util import Part, box, cut_all, cylinder, polar_array, union_all
from v2 import dims as dim


def ring(outer_r, inner_r, h, at=(0, 0, 0)):
    return cq.Workplane("XY").circle(outer_r).circle(inner_r).extrude(h).translate(at)


def polar(r, angle_deg, z=0):
    a = math.radians(angle_deg)
    return (r * math.cos(a), r * math.sin(a), z)


class GlassVase(Part):
    """Seamless 8x12" glass cylinder with a closed bottom."""

    def _build(self):
        body = cylinder(dim.glass_outer_r, dim.glass_h, at=(0, 0, -dim.glass_h))
        body = body.edges("<Z").fillet(5)
        inside_h = dim.glass_h - dim.glass_floor_th
        inside = cylinder(dim.glass_inner_r, inside_h, at=(0, 0, -inside_h))
        inside = inside.edges("<Z").fillet(4)
        return body.cut(inside).edges(">Z").fillet(1.2)


class Fan4010(Part):
    """40x40x10mm axial fan (Noctua NF-A4x10 24V). Blows towards -z."""

    size = 40
    h = 10
    screw_pitch = 32

    def _build(self):
        frame = cq.Workplane("XY").rounded_rect(self.size, self.size, 3.5)
        frame = frame.extrude(self.h).cut(cylinder(19, self.h))
        hole = cylinder(1.7, self.h)
        p = self.screw_pitch / 2
        frame = cut_all(
            frame, [hole.translate((x, y)) for x in (p, -p) for y in (p, -p)]
        )
        strut = box(38.5, 1.8, 1.5)
        return union_all(frame, [strut.rotate_z(45), strut.rotate_z(-45)])

    def rotor(self):
        hub = cylinder(9, self.h - 1.5, at=(0, 0, 1.5)).edges(">Z").fillet(1)
        blade = box(10.5, 9, 0.9).rotate_x(38).translate((13, 0, self.h / 2 + 0.5))
        blades = polar_array(blade, 9)
        return union_all(hub, blades).intersect(cylinder(18.5, 8, at=(0, 0, 1.7)))


class Gasket(Part):
    """Adhesive foam tape, in a groove on the bottom of the Cover. It's 1/8" thick, and
    is modeled as slightly compressed. z=0 is the glass."""

    def _build(self):
        r = dim.gasket_inner_r
        h = dim.cover_bottom_z + dim.gasket_groove_depth
        return ring(r + dim.gasket_w, r, h)


def flap(path, w, th=0.3):
    """Sheet that follows a path of (x, z) points, and is `w` wide. The thickness is
    added on the -x side."""
    pts = [cq.Vector(x, 0, z) for x, z in path]
    segments = []
    for a, b in zip(pts, pts[1:]):
        d = (b - a).normalized()
        n = cq.Vector(d.z, 0, -d.x) * th
        quad = [a - d * th / 2, b + d * th / 2]
        quad += [quad[1] + n, quad[0] + n]
        face = cq.Workplane("XZ").polyline([(p.x, p.z) for p in quad]).close()
        segments.append(face.extrude(w / 2, both=True))
    return union_all(segments[0], segments[1:])


class WickPlug(Part):
    """Felt dot that touches the back of the mister's mesh."""

    r = 4.5
    h = 3.4

    def _build(self):
        return cylinder(self.r, self.h)


class WickStar(Part):
    """Felt cross. The middle sits on the WickPlug, and the arms hang down to the
    bottom of the Tank. z=0 is the underside of the middle part."""

    th = 2
    arm_w = 7
    # distance from the center to where the arms bend down
    bend_r = 15.2

    def _build(self):
        # follow the outside of the chimney down to the floor
        top_r = self.bend_r + 1
        floor_z = dim.tray_floor_z + dim.tank_floor_th + 0.3
        drop = mister_wick_z - floor_z
        bottom_r = 23.5
        arm = (
            cq.Workplane("XZ")
            .moveTo(0, 0)
            .hLineTo(self.bend_r)
            .lineTo(bottom_r, -drop)
            .hLine(self.th)
            .lineTo(top_r + 1, self.th)
            .hLineTo(0)
            .close()
            .extrude(self.arm_w / 2, both=True)
        )
        arms = polar_array(arm.rotate_z(45), 4)
        return union_all(arms[0], arms[1:])


# underside of the WickStar, which rests on the upper o-ring
mister_wick_z = dim.mister_disc_z + 0.7 + 2.8
