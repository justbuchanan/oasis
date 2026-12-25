from util import Part, box, cone, cylinder


class LedOptic(Part):
    """Carclo 20mm optic for Cree X-Lamp LEDs.

    Might try a couple different options, but leaning towards carclo 10140.
    Carclo 20mm optics are all the same size/shape (AFAIK?), but differ in how
    wide the output spot of light is, whether they're frosted or not, etc.

    Note: this is an approximation, not an exact model. See datasheet:
    https://www.carclo-optics.com/sites/default/files/images/optics/10140_iss2_230508.pdf

    Light comes out of the wide end, which is at z=0.
    """

    def __init__(self):
        self.r = 19.6 / 2
        self.top_r = 3.1
        self.h = 9.9
        # angle of the light cone that comes out of the optic
        self.beam_angle = 31.1

        # rectangular tab that sticks out of the +x side at the bottom
        self.tab_w = 2.8
        self.tab_h = 3
        # note: this differs from the datasheet (which says 0.2), but
        # measurement and testing has shown this to be a reasonable value.
        self.tab_l = 1.2

    def _build(self):
        return cone(self.r, self.top_r, self.h).union(self._tab(self.tab_h))

    def pocket(self, h=10, tol=0.06):
        """Cutter for the optic to fit into. `tol` is the gap around the optic."""
        return cylinder(self.r + tol, h).union(self._tab(h, tol))

    def _tab(self, h, tol=0):
        # starts at the center of the optic
        tab_l = self.r + self.tab_l + tol
        return box(tab_l, self.tab_w + 2 * tol, h, at=(tab_l / 2, 0, 0))
