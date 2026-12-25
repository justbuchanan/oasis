import cadquery as cq

import dimensions as v1
from util import Part, box, cone, cut_all, cylinder
from v2 import dims as dim
from v2.purchased import polar


class Cover(Part):
    """Solid outer shell of the lid. It hides everything, and has no wiring in it.

    - the top has no vents, so wires can't be seen and spills can't get in
    - heat leaves through vertical slots around the side
    - notches on the bottom let humid air out between the lid and the glass

    Printed upside down, without supports.
    """

    wall_r = 100
    wall_th = 2.6
    slot_count = 96
    slot_w = 3.2
    # half of the angle of the solid area around the power and usb ports
    alcove_angle = 24

    def _build(self):
        cover = self._shell()
        cover = cut_all(cover, self._vent_slots())
        cover = self._add_port_alcove(cover)
        cover = self._add_screw_posts(cover)
        cover = self._add_reset_tube(cover)
        return cut_all(cover, self._exhaust_notches())

    def _shell(self):
        top, bottom = dim.cover_top_z, dim.cover_bottom_z
        lip = dim.cover_r - self.wall_r
        inner_r = self.wall_r - self.wall_th
        plate_z = top - dim.cover_plate_th
        return (
            cq.Workplane("XZ")
            # base ring, which sits on the glass
            .moveTo(dim.cover_bore_r, bottom)
            .hLineTo(dim.cover_r)
            .vLineTo(bottom + 5)
            .line(-lip, lip)
            # recessed wall
            .vLineTo(plate_z - lip)
            .line(lip, lip)
            .vLineTo(top - 1)
            .line(-1, 1)
            # tapered opening for the Crown
            .hLineTo(crown_r)
            .line(-dim.cover_plate_th, -dim.cover_plate_th)
            .hLineTo(inner_r)
            .vLineTo(bottom + 9)
            .lineTo(dim.cover_bore_r, bottom + 6)
            .close()
            .revolve()
        )

    def _vent_slots(self):
        z = 12
        h = dim.cover_top_z - dim.cover_plate_th - 5 - z
        slot = box(10, self.slot_w, h, at=(self.wall_r - 1, 0, z))
        step = 360 / self.slot_count
        angles = [(i + 0.5) * step for i in range(self.slot_count)]
        return [
            slot.rotate_z(a) for a in angles if abs(a - 270) > self.alcove_angle + 1
        ]

    def _add_port_alcove(self, cover):
        """Recess at the back, so plugs reach the mainboard's connectors and can't
        be seen from above."""
        w = 62
        face_y = -(v1.cap_inner_r + 3.2)
        z, h = dim.cover_bottom_z, dim.cover_top_z - dim.cover_bottom_z
        top_z = dim.cover_top_z - 6
        block = box(w + 5, 24, h - 1, at=(0, face_y - 12 + 1.9, z))
        block = block.intersect(cylinder(self.wall_r, 100, at=(0, 0, -20)))
        cover = cover.union(block)

        # keep the area above the Tray's opening clear
        cover = cover.cut(cylinder(dim.cover_bore_r, 6, at=(0, 0, z)))
        pocket = box(w, 40, top_z - 12, at=(0, face_y - 20, 12)).edges("|Y").fillet(4)
        cover = cover.cut(pocket)

        pcb_top = dim.mainboard_z + v1.mainboard_th
        jack = box(9.6, 20, 11, at=(0, face_y, dim.mainboard_z + 0.4))
        plug = (
            cylinder(5.2, 30)
            .rotate_x(90)
            .translate((0, face_y + 10, dim.mainboard_z + 6.75))
        )
        usb = (
            box(14, 30, 8)
            .edges("|Y")
            .fillet(2.5)
            .translate((0, -98, pcb_top - 2.5))
            .rotate_z(-v1.mainboard_usb_port_angle_deg)
        )
        return cut_all(cover, [jack, plug, usb])

    def _add_screw_posts(self, cover):
        r = 4.5
        z = dim.stack_joint_z + 0.2
        h = dim.cover_top_z - dim.cover_plate_th - z + 0.5
        hole = cylinder(v1.m3_selftap_hole_r, 14, at=(0, 0, z))
        for angle in dim.stack_screw_angles:
            post = cylinder(r, h, at=(dim.stack_screw_r, 0, z))
            # connects the post to the wall
            rib = box(13, 3, h - 5, at=(dim.stack_screw_r + 6.5, 0, z + 5))
            cover = cover.union(post.union(rib).rotate_z(angle))
            cover = cover.cut(hole.translate(polar(dim.stack_screw_r, angle)))
        return cover

    def _add_reset_tube(self, cover):
        """Guides a paperclip to the mainboard's reset button."""
        y = dim.mainboard_back_y - v1.mainboard_button_offset
        z = dim.mainboard_z + v1.mainboard_th + 2.4
        h = dim.cover_top_z - z
        tube = cylinder(3.5, h - 1, at=(0, y, z))
        return cover.union(tube).cut(cylinder(1.75 / 2, h, at=(0, y, z)))

    def _exhaust_notches(self):
        notch = box(16, 13, 3, at=(dim.cover_r - 5, 0, dim.cover_bottom_z))
        return [notch.rotate_z(a) for a in dim.exhaust_angles]


# radius of the Crown's top surface
crown_r = 56


class Crown(Part):
    """Flush lid over the water tank and mister. Lifts out by the grip."""

    grip_r = 13.5
    grip_y = 31.5
    grip_depth = 5.5

    def _build(self):
        th = dim.cover_plate_th
        tol = 0.25
        z = dim.cover_top_z - th
        crown = cone(crown_r - th - tol, crown_r - tol, th, at=(0, 0, z))
        # bowl for the grip
        bowl_z = dim.cover_top_z - self.grip_depth - 1.6
        bowl = cylinder(self.grip_r + 1.6, self.grip_depth + 1, at=(0, 0, bowl_z))
        hollow = cylinder(self.grip_r, self.grip_depth, at=(0, 0, bowl_z + 1.6))
        bar = box(5, 2 * self.grip_r + 1, self.grip_depth, at=(0, 0, bowl_z + 1.6))
        crown = crown.union(bowl.translate((0, self.grip_y)))
        crown = crown.cut(hollow.translate((0, self.grip_y)))
        crown = crown.union(bar.translate((0, self.grip_y)))
        # keeps the tank at room pressure
        crown = crown.cut(cylinder(0.8, 60, at=(9, self.grip_y, 0)))
        text = (
            cq.Workplane("XY", origin=(0, -18, dim.cover_top_z))
            .transformed(rotate=(0, 0, 180))
            .text("Oasis", 15, -0.8, combine=False)
        )
        return crown.cut(text)
