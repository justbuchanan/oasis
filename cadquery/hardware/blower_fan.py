from util import Part, box, cylinder


class BlowerFan(Part):
    """30x30x10mm blower fan.

    https://www.amazon.com/gp/product/B08MKLDGQR

    The air inlet faces +z, the outlet faces +x.
    """

    def __init__(self):
        self.h = 10.4
        self.size = 30
        self.inlet_r = 13
        self.rotor_r = 8.5

        self.outlet_w = 21
        self.outlet_h = 8.3
        # distance between the outlet and the -y side of the fan
        self.outlet_y_offset = 2.5

        # two of the corners are notched to make room for screw heads
        self.notch_size = 5.1
        self.notch_z = 2.8
        self.screw_hole_r = 2.5 / 2

    def _build(self):
        floor_th = 1

        fan = box(self.size, self.size, self.h)
        fan = fan.cut(cylinder(self.inlet_r, self.h, at=(0, 0, floor_th)))
        fan = fan.union(cylinder(self.rotor_r, self.h))

        outlet_y = -self.size / 2 + self.outlet_y_offset + self.outlet_w / 2
        fan = fan.cut(
            box(30, self.outlet_w, self.outlet_h, at=(24, outlet_y, floor_th))
        )

        notch_xy = self.size / 2 - self.notch_size / 2
        hole_xy = self.size / 2 - 1.75 - self.screw_hole_r
        for side in (1, -1):
            notch_at = (side * notch_xy, side * notch_xy, self.notch_z)
            fan = fan.cut(box(self.notch_size, self.notch_size, 30, at=notch_at))
            hole_at = (side * hole_xy, side * hole_xy, 0)
            fan = fan.cut(cylinder(self.screw_hole_r, self.h, at=hole_at))
        return fan

    # The methods below return cutters for the parts that the fan mounts into.

    def pocket(self, wire_slot_h=0, tol=0.2):
        """Space for the fan body to fit into.

        `wire_slot_h` is how far above the fan the slot for its wires extends.
        """
        size = self.size + 2 * tol
        pocket = box(size, size, self.h + tol)

        if wire_slot_h > 0:
            # TODO: this could be a lot better
            slot_x, slot_y = 12, 3
            slot = box(
                slot_x,
                slot_y,
                self.h + wire_slot_h,
                at=((size - slot_x) / 2, (size - slot_y) / 2, 0),
            )
            pocket = pocket.union(slot)
        return pocket

    def inlet_path(self, angle_deg, h=5):
        """Channel above the fan for incoming air, which leads away from the
        center of the fan at `angle_deg`."""
        path_l = 50
        path = cylinder(self.inlet_r, h).union(
            box(path_l, self.inlet_r * 2, h, at=(path_l / 2, 0, 0))
        )
        return path.edges(">Z").fillet(2).translate((0, 0, self.h)).rotate_z(angle_deg)

    def outlet_path(self):
        """Channel for outgoing air, which continues from the fan's outlet."""
        path_l = 30
        # overlap with the fan pocket a bit for a clean cut
        overlap = 0.2
        return box(
            path_l,
            self.outlet_w,
            self.outlet_h,
            at=(
                self.size / 2 - overlap + path_l / 2,
                -self.size / 2 + self.outlet_y_offset + self.outlet_w / 2,
                (self.h - self.outlet_h) / 2,
            ),
        )
