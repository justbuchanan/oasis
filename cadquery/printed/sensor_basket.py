import cadquery as cq

import dimensions as dim
from hardware.sensor_board import SensorBoard
from honeycomb import circle_of_hexagons, hexagons_through_cylinder_wall
from util import Part, both_sides, box, cut_all, cylinder, wedge


class SensorBasket(Part):
    """Small cylindrical part that sits below the underplate and holds the
    humidity sensor board.

    It has two tabs on top that go through slots in the underplate, then lock it
    in place when it's twisted.
    """

    def __init__(self):
        self.th = 2
        self.inner_r = 10
        self.outer_r = self.inner_r + self.th
        # height of the part that's below the underplate
        self.h = 15

        self.tab_h = 4
        self.tab_angle = 35
        # the part of the tab that goes through the underplate is narrower
        self.tab_neck_angle = 20

        self.sensor_board_z = 6

    def _build(self):
        neck_h = dim.underplate_th
        full_h = self.h + neck_h + self.tab_h
        basket = cylinder(self.outer_r, full_h)
        basket = basket.cut(cylinder(self.inner_r, full_h, at=(0, 0, self.th)))
        basket = cut_all(basket, self._vent_holes())

        # cut away everything around the tabs, then narrow down their necks
        around_tabs = wedge(100, 100, 180 - self.tab_angle, at=(0, 0, self.h))
        basket = cut_all(basket, both_sides(around_tabs))
        around_necks = wedge(
            100, neck_h + 0.5, 180 - self.tab_neck_angle, at=(0, 0, self.h)
        )
        basket = cut_all(basket, both_sides(around_necks))

        return basket.union(self._board_holder())

    def _vent_holes(self):
        hex_diameter = 4
        spacing = 1.1
        side = hexagons_through_cylinder_wall(
            inner_r=self.inner_r,
            outer_r=self.outer_r,
            z=self.th + hex_diameter / 2,
            hex_diameter=hex_diameter,
            spacing=spacing,
            cols=3,
        )
        bottom = circle_of_hexagons(self.inner_r, self.th, hex_diameter, spacing)
        return side + bottom

    def _board_holder(self):
        """Rectangular frame that the sensor board drops into."""
        board = SensorBoard()
        z = self.sensor_board_z

        def rounded_box(x, y, h, corner_r):
            return cq.Workplane("XY").rounded_rect(x, y, corner_r).extrude(h)

        holder = rounded_box(board.x + 2, board.y + 2, z + board.th + 2, 1.25)
        # space for the board
        tol = 0.2
        holder = holder.cut(
            rounded_box(board.x + tol, board.y + tol, 10, 1.15).translate((0, 0, z))
        )
        # space for the bottom of the header pins
        header_w = 3
        holder = holder.cut(
            rounded_box(header_w, board.y, 2, 1.5).translate(
                (board.x / 2 - header_w / 2, 0, z - 2)
            )
        )
        # open up the bottom, leaving a small ledge for the board to sit on
        return holder.cut(rounded_box(board.x - 1, board.y - 1, 10, 1.1))

    def underplate_cutters(self):
        """Openings in the underplate for the sensor's cable and for the two
        tabs."""
        h = dim.underplate_th
        tol = 0.12
        angle = self.tab_angle + 2
        # sized for a 4-pin female header
        cable = box(3.5, 11.5, h)
        slot = wedge(self.outer_r + tol, h, angle, inner_r=self.inner_r - tol)
        return [cable, *both_sides(slot.rotate_z(-angle / 2))]
