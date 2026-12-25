"""Export JLCPCB files for a board: gerbers.zip, bom.csv and pos.csv.

usage: fab.py BOARD.kicad_pcb OUTPUT_DIR

The Fabrication-Toolkit plugin doesn't support KiCad 10, so this only borrows
its table of rotation corrections.
"""

import csv
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import pcbnew

ROTATIONS = (
    Path(__file__).parent.parent / "Fabrication-Toolkit/plugins/transformations.csv"
)
LAYERS = {
    2: "F.Cu,F.Mask,F.Paste,F.SilkS,Edge.Cuts,B.Mask",
    4: "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.SilkS,B.SilkS,Edge.Cuts",
}


def rotation_offset(footprint_name, table):
    for pattern, offset in table:
        if re.search(pattern, footprint_name):
            return offset
    return 0.0


def center(footprint):
    """JLCPCB places parts by their center. Connectors in KiCad start at pin 1."""
    if footprint.GetAttributes() & pcbnew.FP_THROUGH_HOLE:
        box = pcbnew.BOX2I()
        for pad in footprint.Pads():
            if pad.GetNumber():  # skip locating pegs
                box.Merge(pad.GetBoundingBox())
        return box.GetCenter()
    return footprint.GetPosition()


def natural(ref):
    return [int(s) if s.isdigit() else s for s in re.split(r"(\d+)", ref)]


def main(board_file, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    board = pcbnew.LoadBoard(board_file)
    with open(ROTATIONS) as f:
        table = [(r[0], float(r[1])) for r in list(csv.reader(f))[1:] if r]

    groups, places = {}, []
    for fp in sorted(board.GetFootprints(), key=lambda f: natural(f.GetReference())):
        part = fp.GetFieldText("LCSC Part #") if fp.HasField("LCSC Part #") else ""
        if not part or fp.IsDNP():
            continue
        name = str(fp.GetFPID().GetLibItemName())
        ref = fp.GetReference()
        groups.setdefault((part, fp.GetValue(), name), []).append(ref)
        angle = fp.GetOrientationDegrees()
        if fp.IsFlipped():
            angle = 180 - angle  # as seen from above the part
        angle = (angle + rotation_offset(name, table)) % 360
        pos = center(fp)
        side = "bottom" if fp.IsFlipped() else "top"
        x, y = pcbnew.ToMM(pos.x), -pcbnew.ToMM(pos.y)
        places.append([ref, f"{x:.3f}", f"{y:.3f}", f"{angle:g}", side])

    with open(out / "bom.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Footprint", "Quantity", "Value", "LCSC Part #"])
        for (part, value, name), refs in groups.items():
            w.writerow([", ".join(refs), name, len(refs), value, part])
    with open(out / "pos.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Rotation", "Layer"])
        w.writerows(places)

    with tempfile.TemporaryDirectory() as tmp:
        layers = LAYERS[board.GetCopperLayerCount()]
        cli = ["kicad-cli", "pcb", "export"]
        subprocess.run(
            cli + ["gerbers", "-l", layers, "-o", tmp, board_file], check=True
        )
        subprocess.run(
            cli + ["drill", "--excellon-separate-th", "-o", tmp + "/", board_file],
            check=True,
        )
        with zipfile.ZipFile(out / "gerbers.zip", "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(Path(tmp).iterdir()):
                z.write(f, f.name)
    print(f"{out}: {len(places)} parts, {len(groups)} BOM lines")


if __name__ == "__main__":
    main(*sys.argv[1:])
