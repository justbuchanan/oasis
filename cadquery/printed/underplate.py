import cadquery as cq

import dimensions as dim
from hardware.blower_fan import BlowerFan
from hardware.led_optic import LedOptic
from printed import fan_mounts
from printed.sensor_basket import SensorBasket
from util import Part, both_sides, box, cut_all, cylinder, union_all


# TODO: come up with a better name for this thing - what the hell is an "underplate"?
class Underplate(Part):
    """Attaches to the underside of the Top.

    - mounts for the led optics
    - clips to attach the ledboard above the led optics
    - slots for attaching the SensorBasket on the underside
    - a large hole in the middle for the water tank / mister to pass through
    - the other half of the fan mounts (see `fan_mounts`)
    - pegs and screw holes for attaching to the Top

    z=0 is the bottom of the plate, which the light shines out of.
    """

    def __init__(self):
        self.th = dim.underplate_th
        self.outer_r = dim.cap_inner_r - 0.05
        self.optic = LedOptic()
        # short circular walls that hold the optics in place
        self.optic_wall_r = self.optic.r + 3
        self.optic_wall_h = 2

    def _build(self):
        plate = cylinder(self.outer_r, self.th)
        plate = cut_all(plate, self._water_tank_cutters())
        plate = self._add_led_mounts(plate)
        plate = cut_all(
            plate,
            [
                cutter.translate((0, -dim.sensor_center_r, 0))
                for cutter in SensorBasket().underplate_cutters()
            ],
        )

        # The ring around the perimeter is for structural support - it helps keep
        # the plate from being able to flex too much.
        h = fan_mounts.underplate_block_h
        ring = cylinder(self.outer_r, h).cut(cylinder(self.outer_r - 5, h))
        plate = plate.union(ring)
        plate = plate.union(fan_mounts.fan_blocks(self.outer_r, h))
        plate = self._cut_fans(plate)

        plate = union_all(plate, both_sides(self._mate_peg()))
        return cut_all(plate, both_sides(self._screw_cutter()))

    def _water_tank_cutters(self):
        neck = cylinder(dim.tank_neck_r + 0.3, self.th)
        # notch that the mister's wires can pass through
        wire_w = 3
        wire = box(wire_w, wire_w, self.th, at=(0, -dim.tank_neck_r - wire_w / 2, 0))
        return [neck, wire]

    def _add_led_mounts(self, plate):
        """For each led: a circular wall to hold the optic in place, a hole for
        the light to shine through, and a clip that holds the ledboard."""
        optic = self.optic
        wall = cylinder(self.optic_wall_r, self.optic_wall_h, at=(0, 0, self.th))
        # rotate the optic so its tab doesn't intersect the clip
        pocket = optic.pocket().rotate_z(90).translate((0, 0, self.th))
        light_hole = cylinder(optic.r - 0.75, self.th)

        clip_angle = 7
        clip = (
            ledboard_clip(clip_angle)
            .rotate_z(-clip_angle / 2)
            .translate((0, 0, self.th))
        )

        for angle in dim.led_angles:

            def place(shape):
                return shape.translate((dim.ledboard_center_r, 0, 0)).rotate_z(angle)

            plate = union_all(plate, [place(wall), clip.rotate_z(angle)])
            plate = cut_all(plate, [place(pocket), place(light_hole)])
        return plate

    def _cut_fans(self, plate):
        fan = BlowerFan()
        for cutter in [*fan_mounts.airflow_paths(fan), fan.pocket()]:
            cutter = fan_mounts.place_in_underplate(cutter)
            plate = cut_all(plate, both_sides(cutter))
        return plate

    def _mate_peg(self):
        """Peg with a rounded end that slots into a hole in the Top."""
        r = dim.mate_peg_r
        # shorter than the hole so that it doesn't bottom out
        shaft_h = dim.mate_peg_hole_depth - 1 - r
        peg = cylinder(r, shaft_h).union(
            cq.Workplane("XY").sphere(r).translate((0, 0, shaft_h))
        )
        return peg.translate(
            (dim.mate_peg_center_r, 0, fan_mounts.underplate_block_h)
        ).rotate_z(dim.mate_peg_angle)

    def _screw_cutter(self):
        head_h = 3.5
        cutter = cylinder(6.5 / 2, head_h).union(
            cylinder(dim.m3_passthrough_hole_r, 50, at=(0, 0, head_h))
        )
        return cutter.translate((dim.underplate_screw_center_r, 0, 0)).rotate_z(
            dim.underplate_screw_angle
        )


def ledboard_clip(angle_deg):
    """Clip that holds the outer edge of the ledboard at the height of the top of
    the led optics.

    It spans from the +x axis to `angle_deg`, and z=0 is where the optics sit.
    """
    board_r = dim.ledboard_outer_r
    # how far the clip reaches over and under the board
    overhang = 1
    underhang = 2
    # how far the clip extends outside of the board
    outer_w = 2
    slanted_h = 2
    # vertical gap for the board to fit into, with some room to spare
    slot_h = dim.ledboard_th + 0.3
    board_z = LedOptic().h

    return (
        cq.Workplane("XZ")
        # vertical support
        .moveTo(board_r + outer_w, 0)
        .hLineTo(board_r - underhang)
        .vLineTo(board_z)
        # slot for the board
        .hLineTo(board_r)
        .vLine(slot_h)
        .hLine(-overhang)
        # slanted top guides the board into the slot
        .lineTo(board_r + outer_w, board_z + slot_h + slanted_h)
        .close()
        .revolve(angle_deg)
    )
