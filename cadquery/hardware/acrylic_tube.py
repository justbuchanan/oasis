import cadquery as cq

import dimensions as dim
from util import Part


class AcrylicTube(Part):
    """Circular wall of the terrarium, made out of a bent sheet of acrylic."""

    def __init__(self):
        self.h = dim.acrylic_sheet_w
        # note: the part where the sheet overlaps itself is twice as thick
        self.th = dim.acrylic_sheet_th
        self.outer_r = dim.acrylic_tube_r + self.th / 2

    def _build(self):
        return (
            cq.Workplane("XY")
            .circle(self.outer_r)
            .circle(self.outer_r - self.th)
            .extrude(self.h)
        )
