# Command line and Python

Everything the GUI does also works without it: describe the scene in a JSON file, the
*config*, and render it from a terminal. If you installed isoblend, but `isoblend` is not
found, switch the virtual environment on, see [Next time](INSTALLATION.md#next-time).

## Commands

| Command | What it does |
|---|---|
| `isoblend gui [file]` | opens the GUI, with a file if you give one |
| `isoblend inspect <file>` | shows the fields, bounds and metadata of a data file |
| `isoblend check <config.json>` | extracts the surfaces of one frame, without Blender |
| `isoblend render <config.json>` | renders the images and the video |
| `isoblend blender` | shows which Blender isoblend uses |

`isoblend <command> --help` lists all options.

## Render your first config

Look up the field names in your data file:

```bash
isoblend inspect flow.vtu
```

Save a config, for example `flow.json`. This one draws the surfaces at ±30 % of the maximum
of the field `ux` in a 3D file:

```json
{
  "schema_version": 1,
  "sources": {"flow": {"path": "flow.vtu"}},
  "coordinates": {"system": "cartesian3d"},
  "isosurfaces": [{"source": "flow", "field": "ux", "mode": "dual", "levels": [0.3]}]
}
```

Then check and render it:

```bash
isoblend check flow.json
isoblend render flow.json --quick   # fast, low-quality render
isoblend render flow.json           # full quality
```

The [User Guide](USER_GUIDE.md) explains every key of the config. The easiest start is often
to set up the scene in the GUI, click *Save* and change the file by hand.

For an animated resolvent response with its forcing, see
[felics_cylinder_resolvent.json](https://github.com/LuFoxDev/isoblend/blob/main/examples/felics_cylinder_resolvent.json).
Its data is not in the repository: set `FELICS_TESTS` to your checkout of the FELiCS test
cases.

## Render output

Every run gets its own folder `<output.dir>/<name>_<time>/` with the frames and the
effective `config.json`. The video is written next to it. A single-frame run becomes
`<name>_<time>.png`.

If a run was interrupted, render only the missing frames with:

```bash
isoblend render --resume output/RUN_FOLDER
```

## How it works

```
source ─► field ─► expansion ─► sampling ─► quantity ─► isosurface layers ─► scene ─► render
```

| Step | Options |
|---|---|
| **Coordinates** | `cartesian3d` (3D data), `cartesian2d` (2D mode × e<sup>iβz</sup>, travelling or standing), `cylindrical` (meridional (x, r) mode × e<sup>imθ</sup>, with θ cut-out) |
| **Quantity** | `real`, `imag`, `abs`, `phase`, `cos_phase` of q(x, t) = q̂(x) e<sup>−iωt</sup> |
| **Isosurfaces** | `single`, `dual` (±), `multi` levels; relative (× max\|q̂\|) or absolute; any number of layers, e.g. resolvent response + forcing |

isoblend computes the isosurfaces in its own Python and streams them to a
Blender subprocess frame by frame. Amplitudes, the phase reference and the axes
are defined in [Conventions](CONVENTIONS.md).

## Python API

```python
from isoblend.config import load_config
from isoblend.pipeline import Pipeline

pipe = Pipeline(load_config("flow.json"))
pipe.load()
for t in pipe.times():
    for item in pipe.frame(t):
        print(item.label, item.surface.vertices.shape)
```
