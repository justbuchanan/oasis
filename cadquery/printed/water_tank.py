import cadquery as cq

import dimensions as dim
from hardware.fasteners import oring_12x3
from printed.top_plug import TopPlug, TopPlugInlet
from util import Part, cut_all, cylinder, polar_array


class WaterTank(Part):
    """Holds water for the mister. It gets merged into the Top.

    Water goes in through the inlet at z=0. The mister attaches to the neck at
    z=`h`, which points down once the terrarium is assembled.
    """

    def __init__(self, h=dim.underplate_z_in_top):
        self.h = h
        self.shell_th = 2.2
        # the tank is a cylinder that tapers inwards above cylinder_h
        self.cylinder_r = dim.ledboard_inner_r + 5
        self.cylinder_h = 20
        self.top_r = 18
        self.inlet = TopPlugInlet(TopPlug())

    def _build(self):
        envelope = self._envelope()
        # shell() makes it hollow so it can actually store water
        tank = envelope.shell(-self.shell_th)

        # straight cylindrical bit at the top that fits into the underplate
        neck_h = dim.underplate_th + 1
        tank = tank.union(cylinder(dim.tank_neck_r, neck_h, at=(0, 0, self.h - neck_h)))

        # inlet for filling the tank
        tank = tank.cut(cylinder(self.inlet.hole_r, 10))
        tank = tank.union(
            self.inlet.shape.rotate_x(180).translate((0, 0, self.inlet.h))
        )

        tank = tank.union(self._center_post(envelope))
        return cut_all(tank, self._mister_mount_cutters())

    def _envelope(self):
        """Outer shape of the tank, as a solid."""
        return (
            cq.Workplane("XZ")
            .hLine(self.cylinder_r)
            .vLine(self.cylinder_h)
            .lineTo(self.top_r, self.h)
            .hLineTo(0)
            .close()
            .revolve()
            .edges()
            .fillet(3)
        )

    def _center_post(self, envelope):
        """Post between the inlet and the mister, so that the top of the tank
        isn't a problematic overhang for 3d printing. Holes in the post let water
        flow through it."""
        inlet = self.inlet
        post = cylinder(inlet.bottom_outer_r - 2, self.h - inlet.h, at=(0, 0, inlet.h))
        # smoother transition between the inlet and the post
        post = post.union(_cone_on_axis(inlet.bottom_outer_r, inlet.h, 23))
        # hollow out the bottom of the post, in a shape that can be printed
        # without horizontal overhangs
        post = post.cut(_cone_on_axis(inlet.bottom_hole_r + 0.7, inlet.h - 1, 20))
        # flare out at the top to support the end of the tank
        flare = _cone_on_axis(self.top_r + 3, self.h, self.h - 25)
        post = post.union(flare.intersect(envelope))

        hole_r = 3
        # (z, count, angle of the first hole)
        hole_rings = [
            # near the inlet
            (inlet.h + hole_r + 0.5, 4, 0),
            # middle of the post
            (self.h / 2 - 1, 4, 45),
            (self.h / 2 + 6, 4, 0),
            # near the mister, in between the screw holes
            (self.h - self.shell_th - hole_r, 3, 60),
        ]
        radial_hole = cylinder(hole_r, 100).rotate_y(90)
        for z, count, start_angle in hole_rings:
            hole = radial_hole.translate((0, 0, z)).rotate_z(start_angle)
            post = cut_all(post, polar_array(hole, count))
        return post

    def _mister_mount_cutters(self):
        """The mister is held on by a MisterCover and sealed with an o-ring."""
        # should be 4mm minimum for 8mm M3 screws
        screw_hole_depth = 5
        screw_hole = cylinder(
            dim.m3_selftap_hole_r,
            screw_hole_depth,
            at=(dim.mister_screw_center_r, 0, self.h - screw_hole_depth),
        )
        return [
            oring_12x3(tol=0.1).translate((0, 0, self.h)),
            *polar_array(screw_hole, 3),
            # opening for water to get to the mister
            cylinder(dim.mister_hole_r, self.h),
        ]


def _cone_on_axis(r, base_z, tip_z):
    """Cone centered on the z axis, which can point up or down."""
    return (
        cq.Workplane("XZ").moveTo(0, base_z).hLine(r).lineTo(0, tip_z).close().revolve()
    )
