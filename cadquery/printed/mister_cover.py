import dimensions as dim
from util import Part, box, cut_all, cylinder, polar_array, union_all


def mister_flange(th, screw_hole_r):
    """Disc with a hole in the center and 3 screw tabs."""
    flange = cylinder(12, th)
    tab = cylinder(4, th, at=(dim.mister_screw_center_r, 0, 0))
    screw_hole = cylinder(screw_hole_r, th, at=(dim.mister_screw_center_r, 0, 0))

    flange = union_all(flange, polar_array(tab, 3))
    # blend the tabs with the disc
    flange = flange.edges("|Z").fillet(3)
    return cut_all(
        flange, [*polar_array(screw_hole, 3), cylinder(dim.mister_hole_r, th)]
    )


class MisterCover(Part):
    """Small piece that holds the mister disc to the water tank with three M3
    screws. The disc sits on the z=0 side."""

    def __init__(self):
        self.th = 3.5
        # how deep the disc is embedded into the cover
        self.disc_inset = 0.7
        # direction that the mister's wires come out
        self.wire_angle = -60

    def _build(self):
        cover = mister_flange(self.th, dim.m3_passthrough_hole_r)
        wire_channel = box(13, 3, 1.7, at=(13 / 2, 0, 0))
        cover = cover.cut(wire_channel.rotate_z(self.wire_angle))
        return cover.cut(cylinder(8.1, self.disc_inset))
