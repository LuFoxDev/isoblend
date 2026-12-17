# isoblend

Ray-traced isosurface renders and animations of flow fields and flow modes with
[Blender](https://www.blender.org): linear stability (LSA) modes, resolvent
response/forcing pairs, and any scalar or vector field stored in a VTU file.

> **Status: early development.** The data core (readers, 2D→3D expansion,
> sampling, isosurface extraction, config schema) is in place and tested.
> The Blender render layer, geometry and GUI are being ported from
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
