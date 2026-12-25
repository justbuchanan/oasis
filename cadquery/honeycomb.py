"""Grids of hexagonal holes, used for ventilation.

The functions that return cutters are meant to be used with `util.cut_all()`.
"""

import math

import cadquery as cq

from util import cylinder


def hexagon_grid(start, hex_diameter, spacing, rows, cols):
    """Yields the (x, y) center of each hexagon in a tiled grid.

    `hex_diameter` is measured corner to corner, along x. `spacing` is the
    thickness of the walls between hexagons. Odd columns are offset by half a
    row.
    """
    row_spacing = hexagon_row_spacing(hex_diameter, spacing)
    # columns interlock, so they're closer together than hex_diameter
    col_spacing = hex_diameter * 3 / 4 + spacing / math.cos(math.radians(30))

    for col in range(cols):
        for row in range(rows):
            yield (
                start[0] + col * col_spacing,
                start[1] + (row + (col % 2) / 2) * row_spacing,
            )


def hexagon_row_spacing(hex_diameter, spacing):
    return math.sqrt(3) / 2 * hex_diameter + spacing


def hexagon_prism(diameter, h):
    return cq.Workplane("XY").polygon(nSides=6, diameter=diameter).extrude(h)


def circle_of_hexagons(r, h, hex_diameter, spacing):
    """Cutters that fill a circle with hexagons. Those that cross the edge of the
    circle are clipped to it."""
    pitch = hex_diameter + spacing
    bounds = cylinder(r, h)
    prism = hexagon_prism(hex_diameter, h)

    cutters = []
    # TODO: rows,cols calculation could be a lot better
    for x, y in hexagon_grid(
        start=(-r, -r),
        hex_diameter=hex_diameter,
        spacing=spacing,
        rows=math.ceil(2.3 * r / pitch) + 1,
        cols=math.ceil(2.8 * r / pitch) + 1,
    ):
        center_dist = math.hypot(x, y)
        if center_dist > r + hex_diameter:
            continue
        cutter = prism.translate((x, y))
        if center_dist >= r - hex_diameter:
            cutter = cutter.intersect(bounds)
        cutters.append(cutter)
    return cutters


def hexagons_through_cylinder_wall(
    inner_r, outer_r, z, hex_diameter, spacing, cols, keep=lambda angle_deg: True
):
    """Cutters for hexagons that go through the wall of an upright cylinder.

    The hexagons are oriented with a corner pointing up so that there is no flat
    overhang to print. They taper towards the center, so the walls between them
    have a constant angular width.

    `z` is the center of the lowest hexagons and `cols` is how many are stacked
    vertically. `keep(angle_deg)` decides which positions get a hole.
    """
    # extend past the wall on both sides for a clean cut
    inner_r -= 1
    outer_r += 1
    cutter = (
        cq.Workplane("XY")
        .polygon(nSides=6, diameter=hex_diameter * inner_r / outer_r)
        .workplane(offset=outer_r - inner_r)
        .polygon(nSides=6, diameter=hex_diameter)
        .loft()
        .rotate_y(90)
        .translate((inner_r, 0, 0))
    )

    # lay out a flat grid, then wrap it around the cylinder
    circumference = 2 * math.pi * outer_r
    rows = round(circumference / hexagon_row_spacing(hex_diameter, spacing))
    cutters = []
    for height, arc_len in hexagon_grid(
        (z, 0), hex_diameter, spacing, rows=rows, cols=cols
    ):
        angle = arc_len * 360 / circumference
        if keep(angle):
            cutters.append(cutter.translate((0, 0, height)).rotate_z(angle))
    return cutters
