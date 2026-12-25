from util import Part, box, cylinder


class MisterDisc(Part):
    """Ultrasonic disc that turns water into mist. The top faces +z."""

    def __init__(self):
        self.r = 8
        self.th = 0.7

    def _build(self):
        disc = cylinder(self.r, self.th)
        # rough stand-in for connecting wires
        disc = disc.union(box(4, 2.5, self.th * 2, at=(self.r, 0, 0)))
        # outdent on the bottom of the disc
        return disc.union(cylinder(2, 0.1, at=(0, 0, -0.1)))
