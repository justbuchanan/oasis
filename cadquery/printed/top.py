import cadquery as cq

import dimensions as dim
from hardware.blower_fan import BlowerFan
from honeycomb import hexagon_grid, hexagon_prism, hexagons_through_cylinder_wall
from printed import fan_mounts
from printed.caps import cap
from printed.water_tank import WaterTank
from util import Part, both_sides, box, cone, cut_all, cylinder


class Top(Part):
    """Top piece of the terrarium, which contains most of the complexity:

    - mount for the mainboard, with openings for its power jack, usb port, and
      reset button
    - water tank, with an inlet for the TopPlug and a mount for the mister
    - mounts for the two fans
    - holes that the Underplate's pegs and screws go into
    - vent holes to let heat from the ledboard escape

    This is modeled upside down: the outside surface is at z=0 and the inside
    faces +z. The mainboard is on the +y side and the fans are on +x and -x.
    """

    def __init__(self, vent_holes=False):
        # Vent holes make the model quite a bit slower to build and view, so
        # they're off by default.
        self.vent_holes = vent_holes

        self.h = dim.top_h
        self.tube_offset = 31

        self.tank = WaterTank()
        # the mister's wires should point towards the mainboard, which they plug
        # into
        self.tank_rotation = 30

        # Mainboard placement. The components face the outside surface, so the
        # height of the barrel jack determines how far away the board is.
        self.barreljack_tol = 0.2
        self.mainboard_z = dim.cap_th + dim.mainboard_barreljack_h + self.barreljack_tol
        self.mainboard_back_y = dim.cap_inner_r - dim.mainboard_arc_to_back_dist
        self.mainboard_screw_y = self.mainboard_back_y + dim.mainboard_hole_offset
        self.reset_button_y = self.mainboard_back_y + dim.mainboard_button_offset

    def _build(self):
        top = cap(self.h, self.tube_offset)
        if self.vent_holes:
            top = cut_all(top, self._side_vents() + self._surface_vents())
        top = self._add_water_tank(top)
        top = self._add_mainboard_mount(top)
        top = cut_all(top, self._mainboard_port_cutters())
        top = self._add_reset_button_tube(top)
        top = self._engrave_labels(top)
        return self._add_fan_mounts(top)

    # Vent holes
    # --------------------------------------------------------------------------

    _vent_hex_diameter = 8
    _vent_hex_spacing = 2.04

    def _side_vents(self):
        """Holes through the side walls, below where the acrylic tube sits."""
        # (center, half width) of the areas without holes
        solid_areas = [
            (0, 40),  # fan
            (180, 40),  # fan
            (90, 20),  # mainboard ports
        ]

        def keep(angle):
            distances = (abs((angle - a + 180) % 360 - 180) for a, _ in solid_areas)
            return all(d >= w for d, (_, w) in zip(distances, solid_areas))

        return hexagons_through_cylinder_wall(
            inner_r=dim.cap_inner_r,
            outer_r=dim.cap_outer_r,
            z=13,
            hex_diameter=self._vent_hex_diameter,
            spacing=self._vent_hex_spacing,
            cols=2,
            keep=keep,
        )

    def _surface_vents(self):
        """Holes through the flat surface."""

        def keep(x, y):
            r = (x**2 + y**2) ** 0.5
            near_edge = r > dim.cap_inner_r - 8
            near_tank = r < self.tank.cylinder_r + 5
            near_reset_button = abs(x) < 10 and y > 50
            near_fan = abs(x) > dim.cap_inner_r - 20
            return not (near_edge or near_tank or near_reset_button or near_fan)

        hexagon = hexagon_prism(self._vent_hex_diameter, 10)
        grid = hexagon_grid(
            start=(-dim.cap_outer_r, -dim.cap_outer_r),
            hex_diameter=self._vent_hex_diameter,
            spacing=self._vent_hex_spacing,
            rows=23,
            cols=23,
        )
        return [hexagon.translate((x, y)) for x, y in grid if keep(x, y)]

    # Water tank
    # --------------------------------------------------------------------------

    def _add_water_tank(self, top):
        # hole for filling it with water
        top = top.cut(cylinder(self.tank.inlet.hole_r, self.h))
        return top.union(self.tank.shape.rotate_z(self.tank_rotation))

    # Mainboard
    # --------------------------------------------------------------------------

    def _support_cone(self, y):
        """Reinforces the base of a post."""
        r = 3.9
        return cone(3 * r, r, dim.cap_th + 6, at=(0, y, 0))

    def _add_mainboard_mount(self, top):
        """Post that the mainboard is screwed onto."""
        y = self.mainboard_screw_y
        post = cylinder(3.9, self.mainboard_z, at=(0, y, 0))
        post = post.union(self._support_cone(y))
        # the screw hole ends just inside of the flat surface
        hole_z = dim.cap_th + 1
        post = post.cut(
            cylinder(
                dim.m3_selftap_hole_r, self.mainboard_z - hole_z, at=(0, y, hole_z)
            )
        )
        return top.union(post)

    def _mainboard_port_cutters(self):
        tol = self.barreljack_tol
        jack_front_y = dim.cap_inner_r + dim.mainboard_barreljack_overhang + tol

        # rectangular face of the barrel jack, which is recessed into the wall
        jack_l = 10
        jack = box(
            dim.mainboard_barreljack_w + tol,
            jack_l,
            dim.mainboard_barreljack_h + tol,
            at=(
                0,
                jack_front_y - jack_l / 2,
                self.mainboard_z - dim.mainboard_barreljack_h - tol / 2,
            ),
        )

        # round hole for the power plug
        plug_r = 5
        plug_offset_from_mainboard = 6.75
        # TODO: re-evaluate the y offset of this cutout
        plug = (
            cylinder(plug_r, 30)
            .rotate_x(-90)
            .translate((0, jack_front_y, self.mainboard_z - plug_offset_from_mainboard))
        )

        # micro usb port
        usb_w = 15
        usb_h = 9
        usb_l = 40
        usb_offset_from_mainboard = 1.5
        usb = (
            box(usb_w, usb_l, usb_h)
            .edges("|Y")
            .fillet(3)
            .translate(
                (
                    0,
                    dim.cap_inner_r - 1 + usb_l / 2,
                    self.mainboard_z - usb_offset_from_mainboard - usb_h / 2,
                )
            )
            .rotate_z(-dim.mainboard_usb_port_angle_deg)
        )
        return [jack, plug, usb]

    def _add_reset_button_tube(self, top):
        """Tube that guides a paperclip to the mainboard's reset button."""
        y = self.reset_button_y
        button_h = 2
        paperclip_hole_r = 1.75 / 2

        tube = cylinder(4.5, self.mainboard_z - button_h, at=(0, y, 0))
        top = top.union(tube.union(self._support_cone(y)))
        return top.cut(cylinder(paperclip_hole_r, self.h, at=(0, y, 0)))

    # Labels
    # --------------------------------------------------------------------------

    def _engrave_labels(self, top):
        # TODO: what text do we want on top?
        logo = _outside_text("Oasis", size=14, y=-30, rotate_deg=180)
        reset = _outside_text("reset", size=6, y=self.reset_button_y + 5)
        return top.cut(reset).cut(logo)

    # Fans and underplate
    # --------------------------------------------------------------------------

    def _add_fan_mounts(self, top):
        block_h = fan_mounts.top_block_h
        fan = BlowerFan()

        # overlap with the wall a bit so that they get merged
        blocks = fan_mounts.fan_blocks(dim.cap_inner_r + 1, block_h)

        # NOTE: The Top is upside down relative to the underplate, so the angles
        # are negated.
        peg_hole = cylinder(
            dim.mate_peg_r + 0.2,
            dim.mate_peg_hole_depth,
            at=(dim.mate_peg_center_r, 0, block_h - dim.mate_peg_hole_depth),
        ).rotate_z(-dim.mate_peg_angle)

        # TODO: could add a slight countersink so these go in easier
        screw_hole_z = dim.cap_th + 2
        screw_hole = cylinder(
            dim.m3_selftap_hole_r,
            block_h - screw_hole_z,
            at=(dim.underplate_screw_center_r, 0, screw_hole_z),
        ).rotate_z(-dim.underplate_screw_angle)

        pocket = fan_mounts.place_in_top(fan.pocket(wire_slot_h=20))
        for cutter in (pocket, peg_hole, screw_hole):
            blocks = cut_all(blocks, both_sides(cutter))
        top = top.union(blocks)

        # these go through the wall too
        for path in fan_mounts.airflow_paths(fan):
            top = cut_all(top, both_sides(fan_mounts.place_in_top(path)))
        return top


def _outside_text(text, size, y, rotate_deg=0, depth=1):
    """Cutter for text that's readable from the outside (-z side) of the Top."""
    return (
        cq.Workplane("XY", origin=(0, y, 0))
        .transformed(rotate=(180, 0, rotate_deg))
        .text(text, size, -depth, combine=False)
    )
