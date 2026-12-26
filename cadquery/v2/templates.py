"""Full-size cutting templates for the felt wicks.

    python cadquery/v2/templates.py build/cadquery/v2_templates.svg

Print it at 100% scale and check the ruler. Solid lines are cuts and dashed lines are
folds.
"""

import math
import os
import sys

if __name__ == "__main__":
    sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from v2 import dims as dim
from v2.purchased import WickPlug, WickStar, mister_wick_z


def _path(points, dashed=False):
    d = "M" + "L".join(f"{x:.2f} {y:.2f}" for x, y in points)
    return f'<path d="{d}" {"stroke-dasharray=" + chr(34) + "2 1.5" + chr(34) if dashed else ""}/>'


def _rect(x, y, w, h):
    return _path([(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)])


def _circle(x, y, r):
    return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}"/>'


def _text(x, y, text):
    return f'<text x="{x}" y="{y}">{text}</text>'


def wicks(x, y):
    star = WickStar()
    floor_z = dim.tray_floor_z + dim.tank_floor_th + 0.3
    slant = math.hypot(star.bottom_r - star.bend_r, mister_wick_z - floor_z)
    r, w = star.bend_r + slant, star.arm_w / 2
    cx, cy = x + r, y + r
    corner = [(r, w), (w, w), (w, r), (-w, r)]
    outline = []
    for i in range(4):
        c, s = ((1, 0), (0, 1), (-1, 0), (0, -1))[i]
        outline += [(cx + px * c - py * s, cy + px * s + py * c) for px, py in corner]
    b = star.bend_r
    folds = [[(cx + s * b, cy - w), (cx + s * b, cy + w)] for s in (1, -1)] + [
        [(cx - w, cy + s * b), (cx + w, cy + s * b)] for s in (1, -1)
    ]
    return [
        _text(x, y - 2, f"Wick, {star.th}mm felt"),
        _path([*outline, outline[0]]),
        *[_path(f, dashed=True) for f in folds],
        _text(x + 8, y + 20, "Wick dot, 3mm felt"),
        _circle(x + 14, y + 28, WickPlug.r),
    ]


def ruler(x, y):
    ticks = [_path([(x + i * 10, y), (x + i * 10, y + 4)]) for i in range(11)]
    return [_text(x, y - 2, "100mm"), _path([(x, y + 4), (x + 100, y + 4)]), *ticks]


def template_sheet():
    # fits on both US letter and A4 paper
    w, h = 200, 270
    shapes = [
        *wicks(15, 20),
        *ruler(15, 170),
    ]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}mm" height="{h}mm" '
        f'viewBox="0 0 {w} {h}"><style>path,circle{{fill:none;stroke:#000;'
        "stroke-width:.25}text{font:4px sans-serif}</style>"
        + "\n".join(shapes)
        + "</svg>\n"
    )


if __name__ == "__main__":
    with open(sys.argv[1], "w") as f:
        f.write(template_sheet())
