"""Small helpers used by all of the CAD code.

Importing this module also adds a few methods to `cq.Workplane`:
`rotate_x(deg)`, `rotate_y(deg)`, `rotate_z(deg)` and `rounded_rect()`.
"""

from functools import cached_property

import cadquery as cq


class Part:
    """Base class for parts.

    Dimensions are plain attributes, set in `__init__()`. Geometry is only
    built when `.shape` is first accessed, so it's cheap to create a part just to
    look up its dimensions.

    Subclasses implement `_build()`, which returns a `cq.Workplane`.
    """

    @cached_property
    def shape(self):
        return self._build()

    def _build(self):
        raise NotImplementedError


# Primitives. All of these sit on z=0 and are centered on the z axis, then get
# moved by `at`.
# ------------------------------------------------------------------------------


def cylinder(r, h, at=(0, 0, 0)):
    return cq.Workplane("XY").circle(r).extrude(h).translate(at)


def cone(bottom_r, top_r, h, at=(0, 0, 0)):
    return cq.Workplane(cq.Solid.makeCone(bottom_r, top_r, h)).translate(at)


def box(x, y, z, at=(0, 0, 0)):
    return cq.Workplane("XY").rect(x, y).extrude(z).translate(at)


def wedge(r, h, angle_deg, inner_r=0, at=(0, 0, 0)):
    """Slice of a cylinder or ring, which spans from the +x axis to `angle_deg`
    counter-clockwise."""
    return (
        cq.Workplane("XZ")
        .moveTo(inner_r, 0)
        .rect(r - inner_r, h, centered=False)
        .revolve(angle_deg)
        .translate(at)
    )


# Combining shapes
# ------------------------------------------------------------------------------


def polar_array(shape, count):
    """Copies of `shape`, evenly spaced around the z axis."""
    return [shape.rotate_z(i * 360 / count) for i in range(count)]


def both_sides(shape):
    """`shape` and a copy of it on the opposite side of the z axis."""
    return polar_array(shape, 2)


def union_all(body, shapes):
    for shape in shapes:
        body = body.union(shape)
    return body


def cut_all(body, shapes):
    """Cut many shapes out of `body`.

    This does a single boolean operation, which is *much* faster than cutting
    out one shape at a time.
    """
    solids = [solid for shape in shapes for solid in shape.solids().vals()]
    return body.cut(cq.Workplane().newObject(solids))


# Viewing
# ------------------------------------------------------------------------------


def cutaway(shape, remove="+y"):
    """Remove one half of a shape to see what's inside.

    `remove` is the half to remove: "+x", "-x", "+y" or "-y".
    """
    size = 1000
    offset = size / 2 if remove[0] == "+" else -size / 2
    at = (offset, 0) if remove[1] == "x" else (0, offset)
    return shape.cut(box(size, size, size, at=(*at, -size / 2)))


# Workplane extensions
# ------------------------------------------------------------------------------


def _rounded_rect(self, xlen, ylen, fillet_radius):
    # borrowed from https://github.com/CadQuery/cadquery/issues/746
    rect = cq.Workplane().rect(xlen, ylen).val()
    rect = rect.fillet2D(fillet_radius, rect.Vertices())
    return self.eachpoint(lambda loc: rect.moved(loc), True)


cq.Workplane.rounded_rect = _rounded_rect
cq.Workplane.rotate_x = lambda self, deg: self.rotate((0, 0, 0), (1, 0, 0), deg)
cq.Workplane.rotate_y = lambda self, deg: self.rotate((0, 0, 0), (0, 1, 0), deg)
cq.Workplane.rotate_z = lambda self, deg: self.rotate((0, 0, 0), (0, 0, 1), deg)
