import math

import cadquery as cq

import dimensions as v1
from util import Part, box, cone, cut_all, cylinder, union_all
from v2 import dims as dim
from v2.purchased import polar


class Cover(Part):
    """Solid outer shell of the lid. It hides everything.

    - the top has no vents, so wires can't be seen and spills can't get in
    - heat leaves through vertical slots around the side
    - the funnel in the middle goes down into the Tray's well, which keeps water and
      humid air away from the electronics
    - humid air from the Tray's exhaust duct goes out of the slots opposite of the fan

    The only wire in it is the mister's, which is glued into a hole next to the
    mister's connector.

    Printed upside down, without supports.
    """

    wall_r = 100
    wall_th = 2.6
    slot_count = 96
    slot_w = 4
    slot_z = (10.5, 44)
    # recess around the usb port
    alcove_w = 34
    # half of the angle of the solid area around it
    alcove_angle = 13
    # inside of the ledge that sits on the Tray's rim
    ledge_r = dim.tray_upper_r + 0.3

    def _build(self):
        cover = self._shell()
        cover = self._add_port_alcove(cover)
        cover = self._add_exhaust_hood(cover)
        cover = cut_all(cover, self._vent_slots())
        cover = self._add_screw_posts(cover)
        return self._add_funnel(cover)

    def _shell(self):
        top, bottom = dim.cover_top_z, dim.cover_bottom_z
        lip = dim.cover_r - self.wall_r
        inner_r = self.wall_r - self.wall_th
        plate_z = top - dim.cover_plate_th
        groove_top = bottom + dim.gasket_groove_depth
        ledge_z = dim.tray_flange_top_z
        shell = (
            cq.Workplane("XZ")
            # base ring, with a lip around the tape that sits on the glass
            .moveTo(dim.cover_bore_r, groove_top)
            .hLineTo(dim.gasket_inner_r + dim.gasket_w + 0.1)
            .vLineTo(bottom)
            .hLineTo(dim.cover_r)
            .vLineTo(bottom + 5)
            .line(-lip, lip)
            # recessed wall
            .vLineTo(plate_z - lip)
            .line(lip, lip)
            .vLineTo(top - 1)
            .line(-1, 1)
            # tapered opening for the Crown
            .hLineTo(dim.crown_r)
            .line(-dim.cover_plate_th, -dim.cover_plate_th)
            .hLineTo(inner_r)
            # ledge that seals against the Tray's rim
            .vLineTo(ledge_z + 1 + inner_r - self.ledge_r)
            .lineTo(self.ledge_r, ledge_z + 1)
            .vLineTo(ledge_z)
            .hLineTo(dim.cover_bore_r)
            .close()
            .revolve()
        )
        # Gaps in the ledge for the fan, and for condensation to drain at the exhaust
        gaps = [
            box(30, dim.exhaust_w + 4, 12, at=(-90, 0, ledge_z - 1)),
        ]
        # The usb port goes past the ledge here. The block around
        # the port seals against the rim instead.
        w = 2 * v1.mainboard_arc_r * math.sin(math.radians(7.5)) + 8.5
        gap = box(10, w, 12, at=(90, 0, ledge_z - 1))
        gaps.append(gap.rotate_z(dim.usb_angle))
        bore = cylinder(dim.cover_bore_r, 40, at=(0, 0, 0))
        return cut_all(shell, [gap.intersect(bore) for gap in gaps])

    def _vent_slots(self):
        z0, z1 = self.slot_z
        slot = box(10, self.slot_w, z1 - z0, at=(self.wall_r - 1, 0, z0))
        step = 360 / self.slot_count
        # one of the slots is in front of the mainboard's status light
        slot0_deg = dim.status_led_angle % step
        # most of the slots that are open to the exhaust
        exhaust_deg = 8
        slots = []
        for i in range(self.slot_count):
            a = slot0_deg + i * step
            near_usb = abs(a - dim.usb_angle) <= self.alcove_angle + 1
            from_exhaust = abs(a - dim.exhaust_angle)
            blank = exhaust_deg < from_exhaust < dim.exhaust_keepout_deg
            if not (near_usb or blank):
                slots.append(slot.rotate_z(a))
        return slots

    def _add_port_alcove(self, cover):
        """Recess at the back, so the usb plug reaches the mainboard and can't be
        seen from above."""

        def place(shape):
            return shape.rotate_z(dim.usb_angle - 270)

        w = self.alcove_w
        face_y = -(v1.cap_inner_r + 3.2)
        z, h = dim.cover_bottom_z, dim.cover_top_z - dim.cover_bottom_z
        top_z = dim.cover_top_z - 6
        z0 = dim.tray_flange_top_z
        block = box(w + 5, 24, h - 1 - (z0 - z), at=(0, face_y - 12 + 1.9, z0))
        block = block.intersect(cylinder(self.wall_r, 100, at=(0, 0, -20)))
        cover = cover.union(place(block))

        floor_z = 8
        pocket = box(w, 40, top_z - floor_z, at=(0, face_y - 20, floor_z))
        pocket = pocket.edges("|Y").fillet(4)
        cover = cover.cut(place(pocket))

        pcb_top = dim.mainboard_z + v1.mainboard_th
        # Big enough for the plastic part of the plug, since it has to go in past the
        # wall. It extends down for a right-angle plug.
        usb_z = pcb_top + 1.6
        usb = box(14, 20, usb_z + 4 - floor_z, at=(0, face_y, floor_z))
        return cover.cut(place(usb.edges("|Y").fillet(2.5)))

    def _add_exhaust_hood(self, cover):
        """Walls that fit around the Tray's exhaust duct. The air gets out through the vent
        slots."""
        gap, th = 0.4, 1.6
        top = dim.cover_top_z - dim.cover_plate_th + 0.5
        x = dim.exhaust_x + dim.exhaust_wall_th + gap
        w = dim.exhaust_w + 2 * (dim.exhaust_wall_th + dim.exhaust_post_w + gap)
        outside = cylinder(self.wall_r - 1, 100, at=(0, 0, -20))

        def u_shape(z):
            walls = box(40, w + 2 * th, top - z, at=(x + th - 20, 0, z))
            return walls.cut(box(40, w, 100, at=(x - 20, 0, 0))).intersect(outside)

        # stays above the LED board's clip
        hood = u_shape(9)
        # the sides go down to the Tray's rim, outside of the duct
        sides = u_shape(dim.tray_flange_top_z + 0.1)
        sides = sides.cut(cylinder(self.ledge_r, 100, at=(0, 0, -20)))
        # These stop the flap from opening all the way and covering the slots. They're
        # in between slots.
        step = 360 / self.slot_count
        middle = dim.status_led_angle % step + step / 2
        ribs = []
        for i in (-2, 1):
            a = middle + i * step
            r = -dim.exhaust_flap_stop_x / math.cos(math.radians(a))
            rib = box(self.wall_r - 1 - r, 1.6, top - 13, at=(0, 0, 13))
            rib = rib.translate(((self.wall_r - 1 + r) / 2, 0))
            ribs.append(rib.rotate_z(dim.exhaust_angle + a))
        # keeps the flap's hinge pins in their slots
        y = dim.exhaust_w / 2 + dim.exhaust_wall_th + dim.exhaust_post_w / 2
        x, z = dim.exhaust_hinge
        z += dim.exhaust_pin_r + 1.2
        stop = box(4, 2, top - z, at=(x, 0, z))
        stops = [stop.translate((0, s * y, 0)) for s in (1, -1)]
        return union_all(cover, [hood, sides, *ribs, *stops])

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

    def _add_funnel(self, cover):
        """Top part of the well. It gets wider in two steps: over the ledboard, and
        then over the mainboard."""
        plate_z = dim.cover_top_z - dim.cover_plate_th
        outer = self._funnel_profile(0, plate_z)
        inner = self._funnel_profile(dim.funnel_th, plate_z + 0.5)

        def place_dock(shape):
            return shape.rotate_z(dim.mister_dock_angle)

        # shelf for the mister's connector
        x0, x1 = dim.funnel_r - 1, dock_r
        th = dim.funnel_th
        w, z = dock_w, dock_z
        shelf = box(
            x1 - x0 + th,
            w + 2 * th,
            plate_z - z + th,
            at=((x0 + x1 + th) / 2, 0, z - th),
        )
        shelf_hollow = box(x1 - x0 + 4, w, plate_z - z, at=((x0 + x1) / 2 - 2, 0, z))
        # Bars that keep the connector out of any water that lands on the shelf. There's
        # a gap underneath so that it drains.
        bars = [
            box(1.8, w + 1, 1.2, at=(x, 0, z + dock_bar_h - 1.2))
            for x in (x1 - 8, x1 - 3)
        ]
        # Near the top, so that it's never under water. A 2-pin JST PH plug fits through.
        wire = box(6.8, 6, 5.6, at=(x1 - 4, w / 2 + 1, plate_z - 5.8))

        # keeps the fan in its slot
        fan_top = dim.tray_floor_z + dim.fan_size + 0.5
        fan_stop = box(
            3, 12, plate_z - fan_top, at=(dim.fan_x + dim.fan_h / 2, 0, fan_top)
        )
        parts = [outer, place_dock(shelf), fan_stop, *self._board_pegs()]
        cover = union_all(cover, parts)
        cover = cut_all(cover, [inner, place_dock(shelf_hollow), place_dock(wire)])
        return union_all(cover, [*self._key_ribs(), *[place_dock(b) for b in bars]])

    def _board_pegs(self):
        """Peg that goes into the mainboard's front hole. It holds the board down and keeps
        it from turning around its screw."""
        y = dim.mainboard_hole_y
        plate_z = dim.cover_top_z - dim.cover_plate_th
        pcb_top = dim.mainboard_z + v1.mainboard_th
        peg = cylinder(2.8, plate_z - pcb_top, at=(0, y, pcb_top + 0.1))
        peg = peg.union(cylinder(1.45, 2, at=(0, y, pcb_top - 1.4)))
        return [peg.union(cone(0.8, 1.45, 1.2, at=(0, y, pcb_top - 2.6)))]

    def _funnel_profile(self, inset, top_z):
        """Solid shape of the outside of the funnel, or the inside if `inset` is the
        thickness of its walls."""
        slanted = inset * 2**0.5
        tip_r = dim.funnel_tip_r - (dim.funnel_tip_th if inset else 0)
        r = dim.funnel_r - inset
        top_r = dim.funnel_top_r + dim.funnel_th - inset
        # the walls are at r = z + cone_dz, and then r = z + flare_dz
        cone_dz = dim.funnel_tip_r - dim.funnel_cone_z - slanted
        flare_dz = dim.funnel_r - dim.funnel_flare_z - slanted
        return (
            cq.Workplane("XZ")
            .moveTo(0, dim.funnel_tip_z - inset)
            .hLineTo(tip_r)
            .vLineTo(tip_r - cone_dz)
            .lineTo(r, r - cone_dz)
            .vLineTo(r - flare_dz)
            .lineTo(top_r, top_r - flare_dz)
            .vLineTo(top_z)
            .hLineTo(0)
            .close()
            .revolve()
        )

    def _key_ribs(self):
        """The tab on the Tank fits in between these, so that the Tank can't turn."""
        r0 = dim.funnel_r - dim.funnel_th + 0.1
        r1 = dim.funnel_top_r + 0.2
        plate_z = dim.cover_top_z - dim.cover_plate_th
        # bottom edge is inside of the funnel's wall
        z0 = dim.funnel_flare_z + 1
        rib = (
            cq.Workplane("XZ")
            .moveTo(r0, z0)
            .lineTo(r1, z0 + r1 - r0)
            .vLineTo(plate_z)
            .lineTo(r0, plate_z - (r1 - r0))
            .close()
            .extrude(1.6)
        )
        gap = dim.tank_key_w / 2 + 0.5
        # extrude() goes towards -y
        ribs = [rib.translate((0, y, 0)) for y in (-gap, gap + 1.6)]
        return [r.rotate_z(dim.tank_key_angle) for r in ribs]


# shelf for the mister's connector, inside dimensions
dock_r = 66
dock_w = 24
dock_z = 38
dock_bar_h = 2.2


class Crown(Part):
    """Flush lid over the water tank and mister. Lifts out by the grip."""

    # in between the Tank's neck and its tab
    grip_r = 12.6
    grip_y = 40.8
    grip_depth = 5.5

    def _build(self):
        th = dim.cover_plate_th
        tol = 0.25
        z = dim.cover_top_z - th
        crown = cone(dim.crown_r - th - tol, dim.crown_r - tol, th, at=(0, 0, z))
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
