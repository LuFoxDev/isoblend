# isoblend

Ray-traced isosurface renders and animations of flow fields and flow modes with
[Blender](https://www.blender.org): linear stability (LSA) modes, resolvent
response/forcing pairs, and any scalar or vector field stored in a VTU file.

> **Status: early development.** The data core (readers, 2D→3D expansion,
> sampling, isosurface extraction, config schema) and the Blender render layer
> are in place. Geometry (boundaries, STEP) and the GUI are being ported from
> `blender-tsb-viz` — see [docs/ROADMAP.md](docs/ROADMAP.md).

## What it does

```
source ─► field ─► expansion ─► sampling ─► quantity ─► isosurface layers ─► scene ─► render
```

| Step | Options |
|---|---|
| **Source** | FELiCS `.xmf`/`.h5` modes, legacy FELiCS `.h5`, `.vtu` (real or complex `name_real`/`name_imag` pairs) |
| **Coordinates** | `cartesian3d` (3D data), `cartesian2d` (2D mode × e^{iβz}, travelling or standing), `cylindrical` (meridional (x, r) mode × e^{imθ}, with θ cut-out) |
| **Quantity** | `real`, `imag`, `abs`, `phase`, `cos_phase` of q(x, t) = q̂(x) e^{−iωt} |
| **Isosurfaces** | `single`, `dual` (±), `multi` levels; relative (× max\|q̂\|) or absolute; any number of layers, e.g. resolvent response + forcing |

The physics conventions (amplitudes, phase reference, axes) are written down in
[docs/CONVENTIONS.md](docs/CONVENTIONS.md).

## Install (development)

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"     # Windows
# .venv/bin/python -m pip install -e ".[dev]"       # Linux / macOS
```

## Quick check

```bash
isoblend inspect path/to/Mode_Resolvent_Response_Omega_0.700_GainNb_0.xmf
isoblend check examples/felics_cylinder_resolvent.json
```

`check` loads the data, builds the sampled volumes and extracts the isosurfaces
of the first frame without Blender, printing what would be rendered.

## Render

Needs [Blender](https://www.blender.org/download/) 4.2 or newer (tested with
5.0) and, for videos, [ffmpeg](https://ffmpeg.org) on the PATH. Nothing has to
be installed into Blender: isoblend computes the isosurfaces in its own Python
and streams them to a Blender subprocess frame by frame.

```bash
isoblend blender                                   # which Blender will be used
isoblend render examples/felics_cylinder_resolvent.json --quick   # fast preview
isoblend render examples/felics_cylinder_resolvent.json
isoblend render --resume output/felics_cylinder_resolvent_2026-12-17_15-48-12
```

Blender is found via `--blender`, `ISOBLEND_BLENDER`, the PATH, then the usual
install folders. Every run gets its own folder `<output.dir>/<name>_<time>/`
with the frames and the effective `config.json`; the video is written next to
it, and a single-frame run becomes `<name>_<time>.png`. `--resume` renders only
the frames missing in a run folder (e.g. after an interruption).

Scene settings in the config (all optional):

```jsonc
"camera":   {"up_axis": "y",           // physical axis pointing up in the image
             "fit": "surfaces",        // or "data"; ignored when "location" is given
             "view_direction": [-0.45, 0.55, 1.0], "fov_deg": 30, "orthographic": false,
             "location": null, "target": null, "zoom_percent": 0},
"lighting": {"preset": "studio", "intensity": 1.0, "lights": [], "background": [1, 1, 1, 1]},
"render":   {"engine": "CYCLES", "samples": 128, "resolution": [1920, 1080], "device": "auto",
             "view_transform": "Standard", "transparent_background": false},
"surfaces": {"gradient_normals": true, "smooth_iterations": 0, "subdivision_levels": 0},
"output":   {"dir": "output", "video": true, "save_blend": false}
```

Positions are given in the physical coordinates of the data. Per isosurface
layer, `"material": {"preset": "default" | "brushed_glass" | "water", ...}`
selects the look (any further key overrides a preset value, e.g. `"roughness"`).

## Python API

```python
from isoblend.config import load_config
from isoblend.pipeline import Pipeline

pipe = Pipeline(load_config("examples/felics_cylinder_resolvent.json"))
pipe.load()
for t in pipe.times():
    for item in pipe.frame(t):
        print(item.label, item.surface.vertices.shape)
```

## Tests

```bash
pytest
# Optional: integration tests against a FELiCS test-case checkout
ISOBLEND_FELICS_TESTS=/path/to/felics-tests pytest
```

## License

Copyright (C) 2026 Lukas Maximilian Fuchs

isoblend is free software: you can redistribute it and/or modify it under the
terms of the GNU General Public License as published by the Free Software
Foundation, either version 3 of the License, or (at your option) any later
version (`GPL-3.0-or-later`). It comes without any warranty; see
[LICENSE](LICENSE) for details.

Images and videos you make with isoblend are not covered by this license.
