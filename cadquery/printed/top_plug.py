"""Screw-in plug for the water tank, and the threaded inlet it screws into."""

import cadquery as cq
from cq_warehouse.thread import IsoThread

from hardware.fasteners import oring_12x3
from util import Part, cut_all, polar_array, wedge


class TopPlug(Part):
    """Prevents water from spilling if the Top or the terrarium as a whole is
    moved."""

    def __init__(self):
        self.knob_r = 13
        self.knob_h = 5
        self.thread_pitch = 2
        self.thread_major_diameter = 19
        self.shaft_l = 5
        # height (and width) of the chamfer at the end of the shaft
        self.chamfer = 3

    def _build(self):
        threads = IsoThread(
            major_diameter=self.thread_major_diameter,
            pitch=self.thread_pitch,
            length=self.shaft_l,
            external=True,
            end_finishes=("square", "fade"),
        )
        plug = (
            cq.Workplane("XZ")
            .hLine(self.knob_r)
            .vLine(self.knob_h)
            .hLineTo(threads.min_radius)
            .vLine(self.shaft_l)
            .line(-self.chamfer, self.chamfer)
            .hLineTo(0)
            .close()
            .revolve()
        )
        plug = plug.union(threads.cq_object.translate((0, 0, self.knob_h)))

        # knurling on the knob makes it easier to turn by hand
        knurl_count = 36
        knurl = wedge(
            r=self.knob_r + 1.5,
            inner_r=self.knob_r - 0.5,
            h=self.knob_h,
            angle_deg=360 / knurl_count / 2,
        )
        return cut_all(plug, polar_array(knurl, knurl_count))


class TopPlugInlet(Part):
    """Mates with the TopPlug. Although it's modeled as a standalone piece here,
    it gets merged into the water tank.

    The plug goes in from the +z side.
    """

    def __init__(self, plug, flared=True):
        self.h = plug.shaft_l + plug.chamfer + 1
        self.oring_z = 2.8

        # note: if the internal threads and external threads have the same major
        # diameter, they will *exactly* mesh. This means that we want
        # the "female"/internal threads to have a slightly larger diameter so
        # that they actually fit together in real life. The tolerance value
        # below was determined experimentally but could be increased or
        # decreased if the the threads are too tight or loose.
        self.thread_major_diameter = plug.thread_major_diameter + 0.4
        self.thread_pitch = plug.thread_pitch
        # the threads start above the o-ring
        self.thread_z = 4.5

        self.hole_r = self.thread_major_diameter / 2
        self.bottom_hole_r = 7.5
        self.bottom_outer_r = self.hole_r + 2
        # the flare supports the inlet while printing the tank. It's not needed
        # for test prints of just the inlet.
        self.top_outer_r = self.bottom_outer_r + (7 if flared else 0)

    def _build(self):
        threads = IsoThread(
            major_diameter=self.thread_major_diameter,
            pitch=self.thread_pitch,
            length=self.h - self.thread_z,
            external=False,
            end_finishes=("fade", "fade"),
        )
        inlet = (
            cq.Workplane("XZ")
            .moveTo(self.bottom_outer_r, 0)
            .lineTo(self.top_outer_r, self.h)
            .hLineTo(self.hole_r)
            .vLineTo(self.thread_z)
            .lineTo(self.bottom_hole_r, 1)
            .vLineTo(0)
            .close()
            .revolve()
        )
        inlet = inlet.union(threads.cq_object.translate((0, 0, self.thread_z)))
        return inlet.cut(oring_12x3(tol=0.1).translate((0, 0, self.oring_z)))
