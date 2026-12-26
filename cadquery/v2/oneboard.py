"""Lid parts for the version with everything on one board.

The board is a ring with the LEDs underneath and heat sinks on top. It's wider at the
back, where the electronics are. It sits a bit higher than the LED board, so that the
USB-C plug clears the edge of the Tray.
"""

import dimensions as v1
from hardware.led_optic import LedOptic
from printed.underplate import ledboard_clip
from util import box, cone, cut_all, cylinder, union_all, wedge
from v2 import dims as dim
from v2.cover import Cover
from v2.purchased import polar
from v2.tray import Tray, cleat_angles

# how much higher the leds are than with two boards
lift = 3
# bottom of the pcb
board_z = dim.tray_floor_z + LedOptic().h + lift
board_top_z = board_z + v1.mainboard_th
# These have to match the KiCad files.
screw_at = polar(82, 243.5)
# supports under the back of the board, away from the pins of the connectors
support_at = ((84, 273), (84, 301), (84, 316))

# Holder for the RGB status led, behind one of the Cover's slots at the front. It fits a
# round pcb up to 10.2mm across and 3.5mm thick, including the led.
status_led_angle = 90.45
status_led_z = 18
status_led_r = 87.1
status_led_w = 10.6
status_led_th = 3.8


class OneBoardTray(Tray):
    def _build(self):
        return self._add_status_led_holder(super()._build())

    def _add_status_led_holder(self, tray):
        """The led slides in from the top, facing out. Its wires come out of the back."""
        z = dim.tray_floor_z
        r, w, th = status_led_r, status_led_w, status_led_th
        bottom_z = status_led_z - w / 2
        block = box(th + 2.6, w + 3, status_led_z + 7 - z, at=(r, 0, z))
        pocket = box(th, w, 50, at=(r, 0, bottom_z))
        window = box(20, w - 3, 50, at=(r, 0, bottom_z + 1.2))
        block = block.cut(pocket).cut(window)
        return tray.union(block.rotate_z(status_led_angle))

    def _add_led_mounts(self, tray):
        optic = LedOptic()
        z = dim.tray_floor_z
        wall = cylinder(optic.r + 2.4, lift + self.optic_wall_h, at=(0, 0, z))
        pocket = optic.pocket().rotate_z(90).translate((0, 0, z + lift))
        # gets wider at the bottom, to stay out of the light
        r, h = optic.r - 0.75, z + lift - dim.tray_bottom_z
        light_hole = cone(r + 0.5 * h, r, h, at=(0, 0, dim.tray_bottom_z))
        light_hole = light_hole.union(cylinder(r, 1, at=(0, 0, z + lift - 0.5)))
        clip_angle = 7
        clip = ledboard_clip(clip_angle).translate((0, 0, z + lift))
        r = v1.ledboard_outer_r
        foot = wedge(r + 2, lift + 0.1, clip_angle, inner_r=r - 2, at=(0, 0, z))
        clip = clip.union(foot).rotate_z(-clip_angle / 2)
        for angle in dim.led_angles:

            def place(shape):
                return shape.translate((v1.ledboard_center_r, 0, 0)).rotate_z(angle)

            tray = tray.union(place(wall))
            # the board is wider at the back, and has a screw there instead
            if abs(angle - 252) > 1:
                tray = tray.union(clip.rotate_z(angle))
            tray = cut_all(tray, [place(pocket), place(light_hole)])
        return tray

    def _add_mainboard_mount(self, tray):
        z = dim.tray_floor_z
        h = board_z - z
        posts = [cylinder(3.4, h, at=(*screw_at[:2], z))]
        posts += [cylinder(3, h, at=polar(r, a, z)) for r, a in support_at]
        hole = cylinder(v1.m3_selftap_hole_r, 7, at=(*screw_at[:2], board_z - 7))
        return union_all(tray, posts).cut(hole)

    def _add_cable_cleats(self, tray):
        """Only the pair next to the fan. The other pair would be under the board."""
        return super()._add_cable_cleats(tray, cleat_angles[:2])


class OneBoardCover(Cover):
    # recess around the usb port
    alcove_h = 18

    def _add_port_alcove(self, cover):
        def place(shape):
            return shape.rotate_z(dim.usb_angle - 270)

        w = self.alcove_w
        face_y = -(v1.cap_inner_r + 3.2)
        usb_z = board_top_z + 1.6
        z0 = dim.tray_flange_top_z
        # big enough for the plastic part of the plug
        usb = box(14, 24, 8, at=(0, face_y, usb_z - 4))
        pocket_z = usb_z - 4
        block = box(w + 5, 24, self.alcove_h + 6, at=(0, face_y - 12 + 1.9, z0))
        block = block.intersect(cylinder(self.wall_r, 100, at=(0, 0, -20)))
        pocket = box(w, 40, self.alcove_h, at=(0, face_y - 20, pocket_z))
        return cut_all(cover.union(place(block)), [place(pocket), place(usb)])

    def _board_pegs(self):
        """There's no peg for the board, only one that keeps the status led in place."""
        plate_z = dim.cover_top_z - dim.cover_plate_th
        z = status_led_z + 5.1 + 0.6
        peg = box(status_led_th - 1, 4, plate_z - z, at=(status_led_r, 0, z))
        return [peg.rotate_z(status_led_angle)]
