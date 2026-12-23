# Roadmap

isoblend generalises the pipeline of `blender-tsb-viz` (turbulent separation
bubble renders) for any user. Case-specific parts of that repository (ramp
tunnel geometry, PIV/SPOD/PINN readers, laser-sheet planes) stay there and can
later plug into isoblend.

## Phase 0 — project setup ✅

Package layout (`src/isoblend`), `pyproject.toml`, CI, conventions document,
config schema v1.

## Phase 1 — bpy-free core ✅

* `isoblend.io`: one XDMF reader for 2D and 3D (FELiCS `Function` DataItems,
  real/imag pairs, topology), legacy FELiCS `.h5`, VTU with complex pairs,
  FELiCS file-name metadata (ω, analysis, kind, gain number, partner file).
* `isoblend.core`: explicit spanwise symmetry mirroring, Cartesian and
  cylindrical grids, interpolation with hole masking (2D barycentric on a
  Delaunay triangulation, 3D IDW with a distance cut-off), expansion to Q,
  phase reference, quantities, normalisation, marching cubes (incl. the
  (x, r, θ) grid with seam welding).
* `isoblend.config`: schema v1 with unknown-key errors and suggestions.
* `isoblend.pipeline`: sources → volumes → per-frame surfaces.
* CLI: `isoblend inspect`, `isoblend check`.

## Phase 2 — Blender layer ✅ (batch over several sources still open)

Port from blender-tsb-viz `src/blender/`: isosurface objects and smoothing
modifiers, materials (Principled, brushed glass, water), scene (camera
look-at / Euler / ortho, light rig, studio world, colour management),
one frame loop over isosurface layers, ffmpeg assembly, resume, batch over
several sources. `isoblend render cfg.json` launches Blender itself
(cross-platform Blender discovery and dependency installer).

## Phase 3 — geometry ✅

* Boundaries from the mesh: gmsh physical groups / XDMF facet tags + FELiCS
  `boundaries.json` names → 2D boundary lines extruded along z
  (`cartesian2d`) or revolved (`cylindrical`, over its own or the same θ sector),
  3D boundary surfaces used directly.
* Display presets per boundary: `solid`, `solid_grid` (triplanar grid
  shader), `glass`, `empty`.
* STEP import: tessellate with the gmsh Python API (OpenCASCADE) per body,
  then the same presets.
* Crop box shared by geometry and isosurfaces.

## Phase 4 — GUI ✅

Rebuild the PySide6 + PyVista GUI of blender-tsb-viz on the new schema:
start page as data selector (VTU, FELiCS settings, single mode, past config),
panels for coordinates, geometry (boundary list with preset per boundary),
isosurface layers (incl. a resolvent response/forcing preset), live preview
using the same core as the render.

## Phase 5 — FELiCS cases

(Started: `isoblend.felics` finds the settings `.json` of an output file and
pre-fills coordinates, m, mesh and boundary names. Opening a settings file lists
the modes of the case, also when the output folder was renamed, e.g.
`OutModalCompare` for `OutModal`.)

Read a FELiCS settings `.json` (`Case.AnalysisMode`, `Case.CoordinateSystem`,
`Case.m`, `Case.nDim`, `Case.MeshFilePath`, `Export.ExportFolder`,
`BoundaryCondition.BCsFilePath`, `IOResolvent.Omegas`) and list the modes of
the export folder (modal: eigenvalues / `spectrum.csv`; resolvent: ω, gain
number, `gains.csv`), pairing responses with their forcings.

## Phase 6 — release

Docs, small synthetic example data, tagged release; blender-tsb-viz
depends on isoblend.
