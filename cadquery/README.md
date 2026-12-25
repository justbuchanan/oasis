# CAD

The 3d-printed models for this project are designed with [CadQuery](https://github.com/CadQuery/cadquery).

See [CQ-editor's installation instructions](https://github.com/CadQuery/CQ-editor/wiki/Installation).

## Usage

Open `oasis.py` in CQ-editor. By default it shows the full terrarium, which can take a while to render. Edit the bottom of the file to view something else.

To export files (run from the root of the repo):

- `make build/cadquery/top.step`: one part. See `PRINTED_PARTS` in `oasis.py` for the available names.
- `make cadquery`: everything

## Code layout

| File                      | Contents                                                              |
| ------------------------- | --------------------------------------------------------------------- |
| `oasis.py`                | Entry point, list of parts to print                                   |
| `dimensions.py`           | Dimensions that more than one part depends on                         |
| `../oasis_constants.py`   | Dimensions shared with the circuit boards                             |
| `printed/`                | 3d-printed parts                                                      |
| `printed/fan_mounts.py`   | How the fans are positioned and held between the `Top` and `Underplate` |
| `hardware/`               | Models of purchased parts and circuit boards                          |
| `assembly.py`             | Assembled / exploded view of the whole terrarium                      |
| `demos.py`                | Small test prints for checking fit, and demo assemblies               |
| `honeycomb.py`, `util.py` | Helpers                                                               |

## Conventions

- Each part is a class that inherits from `util.Part`. Dimensions are attributes that are set in `__init__()`. Geometry is built by `_build()` the first time `.shape` is accessed, so creating a part to look up its dimensions is cheap:

  ```python
  top = Top()
  print(top.mainboard_z)  # fast
  show_object(top.shape)  # builds the model
  ```

- A dimension belongs in the class of the part that uses it. If a second part needs it, move it to `dimensions.py`.
- Functions and variables called "cutters" are shapes that get cut out of something else.
- When cutting many shapes, use `util.cut_all()`. It's much faster than calling `.cut()` in a loop.
- `Top` is modeled upside down, in the same orientation that it's printed in. `Underplate` is right side up.
- Lengths are in mm, angles are in degrees.
- Abbreviations: l=length, w=width, h=height, th=thickness, r=radius, tol=tolerance
