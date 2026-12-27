<h1 align="center">
  <img src="src/isoblend/gui/logo.png" alt="isoblend" width="420">
</h1>

<p align="center">
  Ray-traced isosurface images and videos of 2D and 3D fields, rendered with
  <a href="https://www.blender.org">Blender</a>. This tool was created specifically to work with results from the software <a href="https://gitlab.com/felics-group/FELiCS">FELiCS</a> but it also works with other data.  
</p>

## What you can use it for

- **Show flow modes in 3D.** Render linear stability (LSA) modes and resolvent
  response/forcing pairs, also when the mode was computed in 2D: isoblend
  extends it along the span (e<sup>iβz</sup>) or around the axis (e<sup>imθ</sup>).
- **Animate a mode** over its oscillation period, as image frames and a video.
- **Render isosurfaces of any scalar or vector field** stored in a VTU file,
  for example a mean flow.
- **Place the flow in its geometry.** Add walls and bodies from the simulation
  mesh or a STEP file, as solid metal or glass.

You can set everything up in a GUI with a live preview, or write a JSON config
and render from the command line. You don't need to know Blender.

| Input | Formats |
|---|---|
| Flow data | [FELiCS](#felics-cases) modes (`.xmf`/`.h5`), `.vtu` |
| Geometry (optional) | gmsh `.msh`, STEP |

## Installation

You need:

- [Python](https://www.python.org/downloads/) 3.11 or newer
- [Blender](https://www.blender.org/download/) 4.2 or newer (tested with 5.0)
- [ffmpeg](https://ffmpeg.org) on the PATH, only for videos

**Windows** (PowerShell)

```powershell
git clone https://github.com/LuFoxDev/isoblend.git
cd isoblend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[gui,step]"
```

If PowerShell refuses to run `Activate.ps1`, run
`Set-ExecutionPolicy -Scope Process RemoteSigned` first. It applies to the
current window only.

**Linux / macOS**

```bash
git clone https://github.com/LuFoxDev/isoblend.git
cd isoblend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[gui,step]"
```

The extras are optional: `gui` installs the graphical interface, `step` the CAD
import (gmsh). Nothing has to be installed into Blender itself.

Check that isoblend finds Blender:

```bash
isoblend blender
```

If it doesn't, set the `ISOBLEND_BLENDER` environment variable to the Blender
executable, or pass `--blender PATH` to `isoblend blender` and `isoblend render`.

## Quick start

### With the GUI

```bash
isoblend gui
```

1. Open a data file, or drop it onto the window.
2. Go through the pages on the left. The preview on the right follows your changes.
3. Click *Quick render* for a fast test, then *Render* for the final result.

### From the command line

Look up the field names in your data file:

```bash
isoblend inspect flow.vtu
```

Save a config, for example `flow.json`. This one draws the surfaces at ±30 % of
the maximum of the field `ux` in a 3D file:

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
isoblend check flow.json            # extract the surfaces of one frame, without Blender
isoblend render flow.json --quick   # fast, low-quality render
isoblend render flow.json           # full quality
```

For an animated resolvent response with its forcing, see
[examples/felics_cylinder_resolvent.json](examples/felics_cylinder_resolvent.json).
Its data is not in this repository: set `FELICS_TESTS` to your checkout of the
FELiCS test cases.

---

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
are defined in [docs/CONVENTIONS.md](docs/CONVENTIONS.md).

## GUI

```bash
isoblend gui path/to/file         # or: isoblend-gui, python -m isoblend.gui
```

The GUI opens data files, FELiCS settings `.json` files and saved configs.

- **Preview** runs the same pipeline as the render at a reduced sampling
  resolution, with a frame slider over the period.
- ***Show Render view*** shows what the render camera will see; ***Use this view
  as Render view*** makes the current preview view the render camera. A red
  warning next to the buttons tells you when the two differ.
- ***Quick render*** and ***Render*** start Blender and show the frames as they
  come in. The *Preview* and *Render* tabs switch between the two views.
- **?** in the corner of a box explains its options. The texts are in
  [src/isoblend/help/options.md](src/isoblend/help/options.md); after an edit,
  the GUI shows the change at the next click.
- ***A−*** / ***A+*** (Ctrl −, Ctrl +, Ctrl 0) change the text size.

### FELiCS cases

Open a FELiCS settings `.json` to list the modes of the case. If you open a
single output file instead, the settings file is found automatically. It fills in
the coordinate system, m / β, the mesh and the boundary names. A resolvent
response is paired with its forcing.

## Render output

Every run gets its own folder `<output.dir>/<name>_<time>/` with the frames and
the effective `config.json`. The video is written next to it. A single-frame run
becomes `<name>_<time>.png`.

If a run was interrupted, render only the missing frames with:

```bash
isoblend render --resume output/RUN_FOLDER
```

## Configuration

All settings below are optional. Positions are given in the physical coordinates
of the data.

<details>
<summary><b>Camera, lighting and render settings</b></summary>

```jsonc
"camera":   {"up_axis": "y",           // physical axis pointing up in the image
             "fit": "surfaces",        // or "data"; ignored when "location" is given
             "rotation_deg": [15, 15, 0], "fov_deg": 30, "orthographic": false,
             "location": null, "target": null},
"lighting": {"preset": "studio", "intensity": 1.0, "lights": [], "background": [1, 1, 1, 1]},
"render":   {"engine": "CYCLES", "samples": 128, "resolution": [1920, 1080], "device": "auto",
             "view_transform": "Standard", "transparent_background": false},
"surfaces": {"gradient_normals": true, "smooth_iterations": 0, "subdivision_levels": 0},
"output":   {"dir": "output", "video": true, "save_blend": false}
```

</details>

<details>
<summary><b>Materials</b></summary>

Each isosurface layer can choose its look with
`"material": {"preset": "default" | "brushed_glass" | "water", ...}`.
Any further key overrides a preset value, e.g. `"roughness"`.

</details>

<details>
<summary><b>Geometry: walls and bodies</b></summary>

```jsonc
"geometry": {"mesh": "mesh/cylinder.msh",            // gmsh .msh with physical groups
             "boundary_names": "boundaries.json",    // FELiCS tag → name (optional)
             "boundaries": {"wall": {"display": "solid_grid", "grid_spacing": 0.5},
                            "inlet": {"display": "glass", "alpha": 0.4}},
             "step": [{"path": "chamber.step", "scale": 0.001, "display": "glass"}],
             "crop": true}
```

- `display` is `solid`, `solid_grid` (metal with grid lines), `glass` or `empty`
  (hidden). Boundaries you don't list get a default from their name: walls
  solid, in-/outflow and far field hidden.
- `material` changes the look of a boundary or CAD file, e.g.
  `"material": {"roughness": 0.5, "metallic": 0}`. The options per display are
  explained in the GUI and listed in
  [src/isoblend/materials.py](src/isoblend/materials.py).
- Without a mesh, the outline of the data mesh is used, with bodies inside the
  domain shown solid.
- 2D boundaries are extruded along z (`cartesian2d`, with end caps on bodies) or
  revolved over `geometry.theta_range_deg` (`cylindrical`; default: the sector of
  the data).
- Everything is cut to the sampled box.

</details>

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

## Development

```bash
python -m pip install -e ".[gui,step,dev]"
ruff check src tests
pytest
```

To also run the integration tests, set `ISOBLEND_FELICS_TESTS` to a checkout of
the FELiCS test cases.

## Acknowledgement

If you use an image or video made with isoblend, for example in a paper, a talk
or on a website, I kindly ask you to acknowledge this repository:

> Rendered with isoblend (https://github.com/LuFoxDev/isoblend)

## License

Copyright (C) 2026 Lukas Maximilian Fuchs

isoblend is free software: you can redistribute it and/or modify it under the
terms of the GNU General Public License as published by the Free Software
Foundation, either version 3 of the License, or (at your option) any later
version (`GPL-3.0-or-later`). It comes without any warranty; see
[LICENSE](LICENSE) for details.

Images and videos you make with isoblend are not covered by this license. The
[acknowledgement](#acknowledgement) is a request, not a license condition.
