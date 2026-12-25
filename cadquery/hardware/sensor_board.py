import cadquery as cq

import dimensions as dim
from util import Part, box, cylinder


class SensorBoard(Part):
    """Breakout board for the SHT30 temperature/humidity sensor.

    Rough model of https://www.amazon.com/dp/B0CN32WXJY. No datasheet found, so
    these are all measured dimensions.

    The sensor is on the bottom, the header pins are on top along the +x side.
    """

    def __init__(self):
        self.x = 12.66
        self.y = 10.56
        self.th = 1.6

    def _build(self):
        # distances below are measured from the edges of the board
        right, top = self.x / 2, self.y / 2
        left, bottom = -right, -top

        pin_hole_r = 0.68
        left_pins = [
            (left + 0.65 + pin_hole_r, top - 6.05 - pin_hole_r),
            (left + 0.65 + pin_hole_r, bottom + 1 + pin_hole_r),
        ]
        header_pins = [
            (right - 0.65 - pin_hole_r, top - 0.8 - pin_hole_r - 2.5 * i)
            for i in range(4)
        ]
        mount_hole_r = dim.m3_passthrough_hole_r

        board = cq.Workplane("XY").rounded_rect(self.x, self.y, 1).extrude(self.th)
        board = board.cut(
            cylinder(
                mount_hole_r,
                self.th,
                at=(left + 1 + mount_hole_r, top - 1.1 - mount_hole_r),
            )
        )
        for x, y in left_pins + header_pins:
            board = board.cut(cylinder(pin_hole_r, self.th, at=(x, y)))
        for x, y in header_pins:
            board = board.union(_header_pin().translate((x, y, self.th)))

        sensor_at = (left + 2.7 + 2.4 / 2, bottom + 1.85 + 2.4 / 2)
        return board.union(_sht30().rotate_x(180).translate(sensor_at))


def _sht30():
    """SHT30 chip.

    See page 17 of https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/1067/HT_DS_SHT3x_DIS.pdf
    """
    return box(2.4, 2.4, 0.9).cut(cylinder(1.5 / 2, 0.2, at=(0, 0, 0.7)))


def _header_pin():
    metal_pin = box(0.62, 0.62, 11.23, at=(0, 0, -3))
    plastic_base = box(2.44, 2.44, 2.5)
    return metal_pin.union(plastic_base)
