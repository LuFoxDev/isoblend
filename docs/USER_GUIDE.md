# User Guide

All settings of isoblend, in the GUI and in the config file. Each chapter is one page of
the GUI, and each section is one box on that page. The explanations are the ones you get
by clicking **?** in the corner of a box.

New to isoblend? Start with the [tutorials](TUTORIALS.md).

## Contents

1. [Data](#1-data)
    - [1.1 Sources](#11-sources)
    - [1.2 Selected source](#12-selected-source)
    - [1.3 Half-domain symmetry](#13-half-domain-symmetry)
2. [Coordinates](#2-coordinates)
    - [2.1 Coordinate system](#21-coordinate-system)
    - [2.2 Spanwise expansion (Cartesian 2D)](#22-spanwise-expansion-cartesian-2d)
    - [2.3 Azimuthal expansion (cylindrical)](#23-azimuthal-expansion-cylindrical)
    - [2.4 Sampling grid](#24-sampling-grid)
3. [Isosurfaces](#3-isosurfaces)
    - [3.1 Layers](#31-layers)
    - [3.2 Quantity](#32-quantity)
    - [3.3 Levels](#33-levels)
    - [3.4 Look](#34-look)
    - [3.5 Material options](#35-material-options)
4. [Geometry](#4-geometry)
    - [4.1 Boundaries](#41-boundaries)
    - [4.2 Azimuthal expansion of the geometry](#42-azimuthal-expansion-of-the-geometry)
    - [4.3 CAD bodies (STEP)](#43-cad-bodies-step)
    - [4.4 Material options](#44-material-options)
5. [Animation](#5-animation)
    - [5.1 Time](#51-time)
    - [5.2 Phase](#52-phase)
6. [Camera & light](#6-camera--light)
    - [6.1 Camera](#61-camera)
    - [6.2 Light](#62-light)
    - [6.3 Isosurface meshes](#63-isosurface-meshes)
7. [Render](#7-render)
    - [7.1 Blender](#71-blender)
    - [7.2 Output](#72-output)

## Around the window

Start the GUI with the desktop shortcut or with `isoblend gui`. It opens data files, FELiCS
settings files (`.json`) and saved configs. You can also drop a file onto the window. The
[first tutorial](tutorials/01-cylindrical-eigenmode.md) shows the window with screenshots.

- **Preview** follows your changes. It uses the same calculation as the render, at a lower
  resolution. The slider below it moves through the period.
- **Show Render view** shows what the camera of the render sees. **Use this view as Render
  view** makes the current view of the preview the view of the render. A red warning appears
  when the two differ.
- **Quick render** is a fast test in low quality, **Render** gives the final result. The
  tabs *Preview* and *Render* switch between the two pictures.
- **A−** and **A+** change the text size, also with Ctrl −, Ctrl + and Ctrl 0.

**FELiCS cases:** open the settings `.json` of a case to choose from its modes. If you open a
single output file instead, isoblend finds the settings file by itself. It fills in the
coordinate system, m or β, the mesh and the names of the boundaries. A resolvent response is
paired with its forcing.

## How to read the config entries

The GUI saves its settings as a JSON file, the config. You can also write this file by
hand. Below every setting, a line like this shows where it is stored, which values it takes
and what applies if you leave it out:

> **Config:** `coordinates.wavenumber`, number, default `0`

The dot stands for one level of nesting, so this is the key `wavenumber` inside the block
`coordinates`:

```json
{
  "coordinates": { "wavenumber": 10.47 }
}
```

Two parts of a key are placeholders:

- **`<name>`** is a name, for example that of a source in `sources.<name>.path`.
- **`[]`** is one entry of a list, for example one layer in `isosurfaces[].field`.

The examples below leave out the outer braces and show only the keys they explain. If
several settings belong to the same block, write them into one block, as in the complete
example at the start of each chapter.

- **Needed in every config:** `sources` with the `path` of a file, and `isosurfaces` with the
  `field` of a layer. Everything else can be left out.
- **Defaults** apply when a key is missing from the config. When you open a data file, the
  GUI may fill in other values that suit the data.
- **`null`** means empty, like an empty field in the GUI.
- **Colours** are lists of four numbers from 0 to 1: red, green, blue and 1. For example,
  `[1, 0, 0, 1]` is red.
- **Relative paths** start from the folder of the config file.
- **Version:** `schema_version` is the version of the config format. It is `1` and can be
  left out.
- **Comments:** JSON has none, but keys that start with `_`, such as `"_comment"`, are ignored.
- **Typing errors:** an unknown key gives an error message. To check a config without
  rendering, run `isoblend check flow.json`.

---

## 1. Data

This page is stored in the block `sources`. It holds one entry per data file, and the key
of the entry is the name of the source:

```json
"sources": {
  "response": {
    "path": "Mode_Resolvent_Response_Omega_0.700_GainNb_0.xmf",
    "symmetry": { "axis": "y", "mode": "sym", "position": "min" }
  },
  "forcing": {
    "path": "Mode_Resolvent_Forcing_Omega_0.700_GainNb_0.xmf",
    "symmetry": { "axis": "y", "mode": "sym", "position": "min" }
  }
}
```

### 1.1 Sources

The data files used in this scene. Each source has a name, and every isosurface layer picks one source by that name. Most scenes need one source; a resolvent pair uses two (`response` and `forcing`).

#### Add…

Adds another data file: FELiCS `.xmf` / `.xdmf` or `.h5`, or `.vtu` (2D or 3D, real or complex). A new source draws nothing until an isosurface layer uses it.

> **Config:** `sources`, one entry per data file

At least one source is needed. If there is only one, you can also write `"source": { … }`
instead of `"sources": { "main": { … } }`.

```json
"sources": {
  "response": { "path": "response.xmf" },
  "forcing": { "path": "forcing.xmf" }
}
```

#### Rename…

Changes the name. Layers that use the source follow.

> **Config:** no key of its own. The name is the key inside `sources`. If you change it by hand, change it in `isosurfaces[].source` and `geometry.source` too.

#### Remove

Takes the source out of the scene. The file itself is not touched. The last source cannot be removed.

> **Config:** no key of its own. Delete the entry from `sources`, and the layers that use it.

#### Add resolvent forcing

Shown when there is a `response` but no `forcing`. Loads the matching forcing file (same ω and gain number) and adds a layer for it. If the file is not found next to the response, you are asked for it.

> **Config:** no key of its own. The button adds an entry `forcing` to `sources` and a layer to `isosurfaces`.

### 1.2 Selected source

Settings of the source marked in the list above.

In the config, replace `<name>` by the name of the source, for example `response`.

#### File

Path of the data file. Relative paths are relative to the config file.

> **Config:** `sources.<name>.path`, text, required

Use `/` in paths, also on Windows. `${NAME}` is replaced by the environment variable `NAME`.

```json
"sources": { "response": { "path": "results/response.xmf" } }
```

#### Format

| In the GUI | In the config | Meaning |
|---|---|---|
| **auto** | `"auto"` | chosen from the file extension. Right in almost all cases. |
| **xdmf** | `"xdmf"` | `.xmf` / `.xdmf` with its `.h5` files, as written by FELiCS. |
| **felics_h5** | `"felics_h5"` | older FELiCS `.h5` files without an `.xmf`. |
| **vtu** | `"vtu"` | VTK unstructured grid. Fields named `name_real` and `name_imag` are combined into one complex field. |

> **Config:** `sources.<name>.format`, text, default `"auto"`

```json
"sources": { "response": { "format": "vtu" } }
```

#### ω override

Angular frequency of this source. Empty: taken from the file (FELiCS file name or metadata), or 0 if there is none. Only the real part of ω is animated; growth and decay are not shown.

> **Config:** `sources.<name>.omega`, number or `null`, default `null`

```json
"sources": { "response": { "omega": 0.7 } }
```

#### Information line

Dimension, number of points, ω, extent and fields of the file. `(c)` marks complex fields, which can be animated.

> **Config:** not stored, it only shows what is in the file. `isoblend inspect FILE` prints it in the terminal.

#### Only in the config: frequency

Frequency f of the source instead of ω, with ω = 2πf. Set either `frequency_hz` or `omega`, not
both.

> **Config:** `sources.<name>.frequency_hz`, number or `null`, default `null`

```json
"sources": { "response": { "frequency_hz": 120 } }
```

### 1.3 Half-domain symmetry

For data that was computed on only one half of the domain. The missing half is added as a mirror image before anything else happens. If your data covers the full domain, leave this at *nothing*. The geometry is mirrored across the same plane. If a CAD body already covers both halves, only its half on the side of the data is used.

#### Mirror across

The plane that separates the two halves:

| In the GUI | In the config | Meaning |
|---|---|---|
| **nothing** | `"symmetry": null` | the data covers the full domain. |
| **y–z plane (x = const)** | `"x"` | mirrors left and right along x. |
| **x–z plane (y = const)** | `"y"` | mirrors along y. |
| **x–y plane (z = const)** | `"z"` | mirrors along z. Only for 3D data. |

For cylindrical data only x = const is offered, because the azimuthal expansion already covers all directions around the axis.

> **Config:** `sources.<name>.symmetry`, block or `null`, default `null`
>
> **Config:** `sources.<name>.symmetry.axis`, text, default `"z"`

```json
"sources": { "response": { "symmetry": { "axis": "y" } } }
```

#### The plane is a

How the fields continue on the other side. This has to match the boundary condition used in the simulation.

| In the GUI | In the config | Meaning |
|---|---|---|
| **symmetry plane** | `"sym"` | pressure, temperature and the velocity components parallel to the plane are copied. The velocity component normal to the plane changes sign. |
| **antisymmetry plane** | `"antisym"` | the opposite. The normal component is copied and everything else changes sign. |

The normal component is `ux` / `u` for a plane x = const, `uy` / `ur` / `v` for y = const and `uz` / `w` for z = const, or the matching column of a vector field. If your fields have other names, set `normal_components` in the config file.

> **Config:** `sources.<name>.symmetry.mode`, text, default `"sym"`

```json
"sources": { "response": { "symmetry": { "axis": "y", "mode": "antisym" } } }
```

#### Apply to all sources

Shown when there is more than one source. Switched on, all sources are mirrored in the same way, for example a resolvent response and its forcing. Switch it off to give the selected source its own setting, for example when a symmetric mean flow is shown together with an antisymmetric mode.

> **Config:** no key of its own. Give every source the same `symmetry` block, or different ones.

#### Position

Where the plane lies:

| In the GUI | In the config | Meaning |
|---|---|---|
| **minimum of the data** or **maximum of the data** | `"min"` or `"max"` | the plane is that edge of the data. This is the usual case. |
| **a value** | a number | any coordinate. The line below warns you if the plane cuts through the data (the halves overlap) or does not touch it (a gap remains). |

> **Config:** `sources.<name>.symmetry.position`, `"min"`, `"max"`, number or `null`, default `null`

`null` means the maximum of the data. The GUI chooses the edge that is closer to 0.

```json
"sources": { "response": { "symmetry": { "axis": "y", "position": 0 } } }
```

#### Only in the config: normal components

Names of the fields that hold the velocity component normal to the plane, see *The plane is a*.
With `null`, the usual names listed there are used.

> **Config:** `sources.<name>.symmetry.normal_components`, list of names or `null`, default `null`

```json
"sources": { "response": { "symmetry": { "axis": "y", "normal_components": ["velocity_y"] } } }
```

---

## 2. Coordinates

This page is stored in two blocks: `coordinates` (sections 2.1 to 2.3) and `sampling`
(section 2.4). For cylindrical data, for example:

```json
"coordinates": {
  "system": "cylindrical",
  "m": 1,
  "theta_range_deg": [90, 360]
},
"sampling": {
  "resolution": [160, 80, 80],
  "crop": { "x": [-1, 3], "r": [null, 2] },
  "hole_factor": 2.0,
  "smoothing_sigma": 0.5
}
```

### 2.1 Coordinate system

#### System

How the data is turned into a 3D field. For FELiCS results this is filled in from the settings file.

| In the GUI | In the config | Meaning |
|---|---|---|
| **Cartesian 3D (3D data)** | `"cartesian3d"` | the data already is three-dimensional and is used as it is. |
| **Cartesian 2D × e^{iβz}** | `"cartesian2d"` | a 2D field in (x, y) that is continued periodically in the spanwise direction z with the wavenumber β. |
| **Cylindrical (x, r) × e^{imθ}** | `"cylindrical"` | a 2D field in the meridional plane (x along the axis, r outwards) that is continued around the axis with the azimuthal wavenumber m. In 3D, y = r cos θ and z = r sin θ. |

> **Config:** `coordinates.system`, text, default `"cartesian3d"`

```json
"coordinates": { "system": "cylindrical" }
```

### 2.2 Spanwise expansion (Cartesian 2D)

Continues the 2D field in the z direction.

The GUI shows this box only for the system *Cartesian 2D*. For other systems, these keys
have no effect.

#### Wavenumber β

Spanwise wavenumber; the wavelength is 2π/β. In a FELiCS settings file this is `m`. With β = 0 the field does not change along z, and a z range is required.

> **Config:** `coordinates.wavenumber`, number, default `0`

```json
"coordinates": { "wavenumber": 10.47 }
```

#### Wave

| In the GUI | In the config | Meaning |
|---|---|---|
| **travelling e^{iβz}** | `"travelling"` | one oblique wave. During the animation the structures also move along z. |
| **standing cos βz** | `"standing"` | the sum of the waves +β and −β. The structures stay in place along z. The spanwise velocity (`uz`, `w`) follows i sin βz instead of cos βz. |

> **Config:** `coordinates.wave`, text, default `"travelling"`

```json
"coordinates": { "wave": "standing" }
```

#### Periods in z

Length of the domain in z as a number of wavelengths 2π/β.

> **Config:** `coordinates.z_periods`, number above 0, default `1`

```json
"coordinates": { "z_periods": 2 }
```

#### …or z range

Start and end of the domain in z in the units of the data. If both are filled in, they replace *Periods in z*.

> **Config:** `coordinates.z_range`, `[start, end]` or `null`, default `null`

```json
"coordinates": { "z_range": [0, 1.2] }
```

#### Only in the config: spanwise components

Names of the fields that hold the spanwise velocity. They matter only for a standing wave,
see *Wave*. Change this if the field has another name in your data.

> **Config:** `coordinates.spanwise_components`, list of names, default `["uz", "w"]`

```json
"coordinates": { "spanwise_components": ["velocity_z"] }
```

### 2.3 Azimuthal expansion (cylindrical)

Continues the (x, r) field around the x axis.

The GUI shows this box only for the system *Cylindrical*. For other systems, these keys
have no effect on the isosurfaces.

#### Azimuthal m

Azimuthal wavenumber. m = 0 is axisymmetric, m = ±1 a single helix, m = ±2 a double helix. The sign sets the direction of rotation.

> **Config:** `coordinates.m`, number, default `0`

```json
"coordinates": { "m": 1 }
```

#### Rendered sector (°)

The angle that is drawn. 360 draws the full revolution, 270 cuts out a quarter so that the inside is visible, 180 draws one half. This applies to the isosurfaces. The walls can show a different sector, see *Azimuthal expansion of the geometry* on the *Geometry* page.

> **Config:** `coordinates.theta_range_deg`, `[start, end]` in degrees, default `[0, 360]`

The config stores the start and the **end** of the sector, not its size:
end = *Starting at θ* + *Rendered sector*. A sector of 270 that starts at 90 is therefore:

```json
"coordinates": { "theta_range_deg": [90, 360] }
```

#### Starting at θ (°)

Where the sector starts. θ = 0 points along +y and θ = 90 along +z. A cut-out between 0 and 90 (sector 270, start 90) faces the standard camera.

> **Config:** first number of `coordinates.theta_range_deg`, see *Rendered sector*

If you change only the start, change the end by the same amount. Otherwise the size of the
sector changes too. A sector of 180 that starts at 90:

```json
"coordinates": { "theta_range_deg": [90, 270] }
```

### 2.4 Sampling grid

The field is interpolated onto a regular grid, and the isosurfaces are computed on that grid.

#### Resolution

Number of grid points per direction: (x, y, z), or (x, r, θ) for cylindrical data. More points give finer surfaces and need more memory and time. Doubling all three takes eight times the memory. Raise it if surfaces look faceted. The preview uses a fraction of this resolution, which you choose below the preview.

> **Config:** `sampling.resolution`, three whole numbers, each at least 2, default `[200, 100, 100]`

```json
"sampling": { "resolution": [240, 120, 120] }
```

#### Crop x

Range of the domain that is used, in data units. An empty field means the limit of the data. The extent of the data is shown next to the fields; it includes a mirrored half and the spanwise expansion. The geometry is cut to the same box if that is switched on under *Geometry*. A smaller box with the same resolution resolves finer details.

> **Config:** `sampling.crop.x`, `[min, max]`, default: not set (limits of the data)

Use `null` for a limit that you leave empty in the GUI. Leave out a direction that is not
cropped at all.

```json
"sampling": { "crop": { "x": [-1, 5] } }
```

#### Crop y

As *Crop x*, for the y direction.

> **Config:** `sampling.crop.y`, `[min, max]`, default: not set

```json
"sampling": { "crop": { "y": [0, null] } }
```

#### Crop z

As *Crop x*, for the z direction.

> **Config:** `sampling.crop.z`, `[min, max]`, default: not set

```json
"sampling": { "crop": { "z": [-0.5, 0.5] } }
```

#### Crop r

As *Crop x*, for the radial direction of cylindrical data.

> **Config:** `sampling.crop.r`, `[min, max]`, default: not set

```json
"sampling": { "crop": { "r": [null, 2] } }
```

#### Crop to isosurfaces

Sets the crop to the box around the isosurfaces shown in the preview. All frames of the animation count, so that nothing is cut off while the surfaces move. The grid points are then used only where there is something to see, which gives finer surfaces.

- **margin**: space added on every side, in percent of the size of the isosurfaces in that direction. A limit that would lie outside the data stays empty.

Walls are cut to the same box unless *Cut the geometry to the sampled box* is switched off on the *Geometry* page. If you lower a level afterwards, the surfaces grow: use *Reset crop to data* first, then crop again.

> **Config:** no key of its own. The button fills in `sampling.crop`; the margin is not stored.

#### Reset crop to data

Clears all crop limits.

> **Config:** no key of its own. The button empties `sampling.crop`:

```json
"sampling": { "crop": {} }
```

#### Hole mask factor

Decides where the grid lies outside the data, for example inside a body. Unstructured data is bridged only over gaps smaller than this factor times the local mesh spacing.

- **Too large**: surfaces grow into bodies or across concave outlines.
- **Too small**: holes appear in coarse parts of the mesh.

2 suits most meshes. The setting has no effect on data that already lies on a regular grid.

> **Config:** `sampling.hole_factor`, number, default `2`

```json
"sampling": { "hole_factor": 3 }
```

#### Pre-smoothing (voxels)

Width of a Gaussian filter applied to the field before the surfaces are computed, in grid cells. 0 switches it off. Values around 0.5 to 1 remove staircase patterns and noise, but also lower sharp peaks slightly.

> **Config:** `sampling.smoothing_sigma`, number, default `0`

```json
"sampling": { "smoothing_sigma": 0.5 }
```

---

## 3. Isosurfaces

This page is stored in `isosurfaces`, a list with one entry per layer. The examples below
show only the key they explain. A complete list with two layers:

```json
"isosurfaces": [
  {
    "source": "response", "field": "ux", "part": "real",
    "mode": "dual", "levels": [0.2], "scale": "relative", "normalization": "max",
    "colors": [[1.0, 0.15, 0.05, 1], [0.05, 0.15, 1.0, 1]], "alpha": 1.0
  },
  {
    "source": "forcing", "field": "ux",
    "mode": "single", "levels": [0.3], "colors": [[1.0, 0.8, 0.05, 1]],
    "alpha": 0.5, "material": { "preset": "brushed_glass", "roughness": 0.2 }
  }
]
```

### 3.1 Layers

Each layer draws one quantity of one source at one or more levels. All layers are drawn together, for example a resolvent response and its forcing in different colours. The boxes below edit the layer marked in the list.

The first layer is special: it sets the phase reference and the frequency of the animation, and its source provides the outline of the geometry when no mesh is given.

#### Add

New layer with the first field of the first source.

> **Config:** `isosurfaces`, list with one entry per layer

At least one layer is needed.

```json
"isosurfaces": [
  { "source": "main", "field": "ux" },
  { "source": "main", "field": "p", "levels": [0.5] }
]
```

#### Duplicate

Copy of the marked layer, for example to show the same field at a second level with a lower opacity.

> **Config:** no key of its own. Copy the entry in the list.

#### Remove

Deletes the marked layer. The last layer cannot be removed.

> **Config:** no key of its own. Delete the entry from the list.

#### ↑ and ↓

Change the order, and with it which layer comes first.

> **Config:** no key of its own. The order of the list is the order of the layers.

#### Only in the config: name of the layer

A name for the layer. It is used for the objects in the Blender scene and in the log. With
`null`, it is made from the source and the field.

> **Config:** `isosurfaces[].name`, text or `null`, default `null`

```json
"isosurfaces": [{ "name": "axial velocity" }]
```

### 3.2 Quantity

What the surfaces are drawn from. Q is the complex amplitude and q(x, t) = Re[Q e^{−iωt}] the field at time t.

#### Source

One of the sources from the *Data* page.

> **Config:** `isosurfaces[].source`, text, default `"main"`

```json
"isosurfaces": [{ "source": "response" }]
```

#### Field

The variable, for example `ux` or `p`.

> **Config:** `isosurfaces[].field`, text, required

`isoblend inspect FILE` lists the fields of a file.

```json
"isosurfaces": [{ "field": "ux" }]
```

#### Component

Only for vector fields: one component, or the magnitude of the vector (real fields only).

> **Config:** `isosurfaces[].component`, number, `"magnitude"` or `null`, default `null`

Counting starts at 0: 0 is x, 1 is y and 2 is z. Leave it out for scalar fields.

```json
"isosurfaces": [{ "field": "velocity", "component": 0 }]
```

#### Show

| In the GUI | In the config | Meaning |
|---|---|---|
| **Real part** | `"real"` | the physical field q(x, t) at each instant. The usual choice. |
| **Imaginary part** | `"imag"` | the same wave a quarter period earlier. |
| **Magnitude** | `"abs"` | \|Q\|, the envelope of the oscillation. Does not change in time, so a layer with a magnitude stands still. |
| **Phase** | `"phase"` | the phase angle between −π and π. The jump from π to −π appears as an additional surface. |
| **cos(phase)** | `"cos_phase"` | cosine of the phase, between −1 and 1. Shows wave fronts without that jump and independently of the amplitude. |

> **Config:** `isosurfaces[].part`, text, default `"real"`

```json
"isosurfaces": [{ "part": "abs" }]
```

### 3.3 Levels

#### Surfaces

| In the GUI | In the config | Meaning |
|---|---|---|
| **± pair** | `"dual"` | two surfaces at +level and −level, in two colours. The usual choice for oscillating fields. |
| **single** | `"single"` | one surface at the given level. Suited to magnitudes and mean fields. |
| **several levels** | `"multi"` | one surface per level, each with its own colour. Add a minus sign for negative levels. |

> **Config:** `isosurfaces[].mode`, text, default `"dual"`

```json
"isosurfaces": [{ "mode": "single", "levels": [0.3] }]
```

#### Level(s)

The value or values, separated by commas, for example `0.1, 0.3, 0.5`. *single* takes exactly one value. Lower levels give larger surfaces. If a level is above the largest value of the field, nothing is drawn.

> **Config:** `isosurfaces[].levels`, list of numbers, default `[0.2]`

Write a list, even for a single level.

```json
"isosurfaces": [{ "mode": "multi", "levels": [0.1, 0.3, 0.5] }]
```

#### Scale

| In the GUI | In the config | Meaning |
|---|---|---|
| **relative to the maximum** | `"relative"` | the level is multiplied by the normalisation below. 0.2 means 20 % of the peak. |
| **absolute value** | `"absolute"` | the level is in the units of the field. Use this to compare different cases at the same level. |

> **Config:** `isosurfaces[].scale`, text, default `"relative"`

```json
"isosurfaces": [{ "scale": "absolute", "levels": [0.05] }]
```

#### Normalisation

Only used for relative levels.

| In the GUI | In the config | Meaning |
|---|---|---|
| **max** | `"max"` | largest \|Q\| in the sampled box, which is the peak over a full period. Cropping can change it. |
| **median** | `"median"` | median of \|Q\| inside the data. Useful if a few points have extreme values. Levels are then usually greater than 1. |

For the phase the normalisation is always π, and for cos(phase) it is 1. The line below shows the current value.

> **Config:** `isosurfaces[].normalization`, text, default `"max"`

```json
"isosurfaces": [{ "normalization": "median", "levels": [3] }]
```

### 3.4 Look

Appearance of the surfaces in the render. The preview shows colours and opacity, but not the material.

#### Colours

Click a field to choose a colour. A ± pair has one for the positive and one for the negative surface, *several levels* has one per level.

> **Config:** `isosurfaces[].colors`, list of colours, default `[]`

The order is: positive, negative for a ± pair, and the order of the levels for several
levels. Colours that are missing are filled in: red and blue for a ± pair, red for a single
surface. The fourth number has no effect here, use *Opacity* instead.

```json
"isosurfaces": [{ "colors": [[1.0, 0.8, 0.05, 1], [0.05, 0.65, 1.0, 1]] }]
```

#### Opacity

1 is opaque, 0 is invisible. Values below 1 let surfaces behind shine through.

> **Config:** `isosurfaces[].alpha`, number from 0 to 1, default `1`

```json
"isosurfaces": [{ "alpha": 0.5 }]
```

#### Material

| In the GUI | In the config | Meaning |
|---|---|---|
| **default** | `"default"` | slightly glossy, opaque plastic. Clear shapes and the fastest to render. |
| **brushed_glass** | `"brushed_glass"` | tinted, frosted glass with fine streaks. |
| **water** | `"water"` | clear water with a coloured rim. It has its own colour, so the colours above have no effect. |

Glass and water need more samples and look best with Cycles. Choosing a material sets all *Material options* to the values of that material.

> **Config:** `isosurfaces[].material.preset`, text

Without this key, the material is `"default"`.

```json
"isosurfaces": [{ "material": { "preset": "water" } }]
```

### 3.5 Material options

Details of the chosen material for the marked layer. Only the options that the material uses are shown. The preview does not show them; use *Quick render*.

The defaults depend on the *Material*. If a material is not named in the *Config* line, it
does not use the option.

#### Water colour

Colour of the water itself (water only).

> **Config:** `isosurfaces[].material.color`, colour, default `[0.8, 0.94, 1, 1]` for `water`

```json
"isosurfaces": [{ "material": { "preset": "water", "color": [0.6, 0.9, 1, 1] } }]
```

#### Roughness

0 gives sharp, mirror-like reflections, 1 a completely matt surface. For glass, higher values make it look frosted.

> **Config:** `isosurfaces[].material.roughness`, number from 0 to 1, default `0.25` for `default`, `0.28` for `brushed_glass`, `0.015` for `water`

```json
"isosurfaces": [{ "material": { "preset": "default", "roughness": 0.4 } }]
```

#### Metallic

0 is plastic or paint, 1 is metal, which reflects in its own colour.

> **Config:** `isosurfaces[].material.metallic`, number from 0 to 1, default `0.15` for `default`

```json
"isosurfaces": [{ "material": { "preset": "default", "metallic": 0 } }]
```

#### Specular

Strength of the reflections on non-metallic surfaces. 0.5 is typical for plastic.

> **Config:** `isosurfaces[].material.specular`, number from 0 to 1, default `0.6` for `default`

```json
"isosurfaces": [{ "material": { "preset": "default", "specular": 0.3 } }]
```

#### Transmission

How much light passes through. 0 is opaque, 1 is fully clear.

> **Config:** `isosurfaces[].material.transmission`, number from 0 to 1, default `0.75` for `brushed_glass`, `1` for `water`

```json
"isosurfaces": [{ "material": { "preset": "water", "transmission": 0.9 } }]
```

#### Refractive index

How strongly light is bent. Water 1.33, glass 1.45 to 1.5, diamond 2.4. At 1 there is no refraction.

> **Config:** `isosurfaces[].material.ior`, number from 1 to 3, default `1.45` for `brushed_glass`, `1.33` for `water`

```json
"isosurfaces": [{ "material": { "preset": "brushed_glass", "ior": 1.5 } }]
```

#### Brushing

Stretches the reflections along a direction, as on brushed metal. 0 switches it off.

> **Config:** `isosurfaces[].material.anisotropy`, number from 0 to 1, default `0.65` for `brushed_glass`

```json
"isosurfaces": [{ "material": { "preset": "brushed_glass", "anisotropy": 0.3 } }]
```

#### Brushing direction

Turns the brushed reflections. 0 to 1 is one full turn.

> **Config:** `isosurfaces[].material.anisotropy_rotation`, number from 0 to 1, default `0` for `brushed_glass`

```json
"isosurfaces": [{ "material": { "preset": "brushed_glass", "anisotropy_rotation": 0.25 } }]
```

#### Clear coat

Strength of a thin glossy layer on top, like car paint.

> **Config:** `isosurfaces[].material.coat`, number from 0 to 1, default `0` for `default`, `0.8` for `brushed_glass`, `0` for `water`

```json
"isosurfaces": [{ "material": { "preset": "default", "coat": 0.5 } }]
```

#### Coat roughness

Roughness of that layer. 0 is polished.

> **Config:** `isosurfaces[].material.coat_roughness`, number from 0 to 1, default `0.05` for `default`, `0.03` for `brushed_glass`, `0` for `water`

```json
"isosurfaces": [{ "material": { "preset": "default", "coat_roughness": 0.1 } }]
```

#### Rim colour

Colour at the edges, where the surface is seen at a flat angle (water only).

> **Config:** `isosurfaces[].material.rim_color`, colour, default `[0, 0.42, 0.62, 1]` for `water`

```json
"isosurfaces": [{ "material": { "preset": "water", "rim_color": [0.6, 0.9, 1, 1] } }]
```

#### Rim strength

How strongly the rim colour covers the water. 0 switches the rim off.

> **Config:** `isosurfaces[].material.rim_strength`, number from 0 to 1, default `0.55` for `water`

```json
"isosurfaces": [{ "material": { "preset": "water", "rim_strength": 0.3 } }]
```

#### Rim width

Low values keep the rim colour at the very edge, high values spread it inwards.

> **Config:** `isosurfaces[].material.rim_falloff`, number from 0 to 1, default `0.35` for `water`

```json
"isosurfaces": [{ "material": { "preset": "water", "rim_falloff": 0.5 } }]
```

#### Thin film (nm)

Thickness of an oil-like film that produces rainbow colours. 0 switches it off, 300 to 600 is clearly visible.

> **Config:** `isosurfaces[].material.thin_film_thickness`, number from 0 to 2000, default `0` for `water`

```json
"isosurfaces": [{ "material": { "preset": "water", "thin_film_thickness": 400 } }]
```

#### Shadow tint

How much the shadow takes on the colour of the surface. 0 is neutral grey.

> **Config:** `isosurfaces[].material.shadow_tint`, number from 0 to 1, default `0.55` for `brushed_glass`, `0.35` for `water`

```json
"isosurfaces": [{ "material": { "preset": "brushed_glass", "shadow_tint": 0.5 } }]
```

#### Shadow density

Darkness of the shadow. 0 casts no shadow, 1 a black one.

> **Config:** `isosurfaces[].material.shadow_density`, number from 0 to 1, default `0.35` for `brushed_glass`, `0.12` for `water`

```json
"isosurfaces": [{ "material": { "preset": "brushed_glass", "shadow_density": 0.2 } }]
```

#### Reset to preset

Restores the original values of the material.

> **Config:** no key of its own. Delete everything except `preset` from `material`:

```json
"isosurfaces": [{ "material": { "preset": "water" } }]
```

---

## 4. Geometry

This page is stored in the block `geometry`. For example:

```json
"geometry": {
  "mesh": "mesh/cylinder.msh",
  "boundary_names": "boundaries.json",
  "crop": true,
  "theta_range_deg": [90, 360],
  "boundaries": {
    "wall": { "display": "solid_grid", "grid_spacing": 0.5 },
    "inlet": { "display": "glass", "alpha": 0.4 }
  },
  "step": [{ "path": "chamber.step", "scale": 0.001, "display": "glass" }]
}
```

### 4.1 Boundaries

Walls and bodies shown together with the isosurfaces. Boundaries of a 2D mesh are extruded along z or revolved around the axis, depending on the coordinate system.

#### Mesh

Mesh file with named or numbered boundaries (gmsh `.msh` with physical groups). For FELiCS cases it is filled in from the settings. Without a mesh, the outline of the data can be used instead.

> **Config:** `geometry.mesh`, text or `null`, default `null`

```json
"geometry": { "mesh": "mesh/cylinder.msh" }
```

#### Names

FELiCS `boundaries.json`, which gives the boundary numbers their names. Optional.

> **Config:** `geometry.boundary_names`, text or `null`, default `null`

```json
"geometry": { "boundary_names": "boundaries.json" }
```

#### No mesh: use the outline of the data

Derives the boundaries from the edge of the data. Bodies inside the domain are found as separate boundaries. Has no effect if a mesh is given.

> **Config:** `geometry.from_data`, `true` or `false`, default `true`

```json
"geometry": { "from_data": false }
```

#### Cut the geometry to the sampled box

Cuts off everything outside the box of the sampling grid. Switched off, walls can extend beyond the isosurfaces.

> **Config:** `geometry.crop`, `true` or `false`, default `true`

```json
"geometry": { "crop": false }
```

#### Boundary table

One row per boundary. **Elements** is the number of mesh elements.

**Display:**

| In the GUI | In the config | Meaning |
|---|---|---|
| **Solid** | `"solid"` | closed grey surface. |
| **Solid + grid** | `"solid_grid"` | metallic surface with grid lines, which helps to judge sizes. |
| **Glass** | `"glass"` | transparent, so that the flow behind stays visible. |
| **Hidden** | `"empty"` | not drawn. |

Walls and bodies start as *Solid*. Inlets, outlets, far-field, symmetry and unknown boundaries start as *Hidden*.

**Colour** and **Opacity** apply to that boundary only.

> **Config:** `geometry.boundaries`, one entry per boundary, default `{}`
>
> **Config:** `geometry.boundaries.<name>.display`, text, default `"solid"`
>
> **Config:** `geometry.boundaries.<name>.color`, colour or `null`, default `null`
>
> **Config:** `geometry.boundaries.<name>.alpha`, number from 0 to 1, default `1`

The key is the name of the boundary. Boundaries that you don't list start as described above.
If you list one, for example to change its colour, set `display` too: without it, the
boundary is solid, also if it is an inlet or outlet. The colour `null` is light grey, or
clear for glass.

```json
"geometry": {
  "boundaries": {
    "wall": { "display": "solid", "color": [0.6, 0.6, 0.65, 1] },
    "outlet": { "display": "glass", "alpha": 0.4 }
  }
}
```

#### Grid spacing

Distance of the grid lines of *Solid + grid* in data units. Empty: a round value that fits the size of the scene.

> **Config:** `geometry.boundaries.<name>.grid_spacing`, number above 0 or `null`, default `null`

The GUI sets the same value for all boundaries. In the config, each boundary can have its own.

```json
"geometry": { "boundaries": { "wall": { "display": "solid_grid", "grid_spacing": 0.5 } } }
```

#### Only in the config: source of the outline

The source that provides the outline and the symmetry plane of the geometry. With `null`, it is
the source of the first layer.

> **Config:** `geometry.source`, text or `null`, default `null`

```json
"sources": { "mean": { "path": "mean.xmf" } },
"geometry": { "source": "mean" }
```

#### Only in the config: steps around the axis

Angle between two steps when a boundary is revolved around the axis, in degrees. Smaller steps
give rounder walls. Only for cylindrical data.

> **Config:** `geometry.revolve_step_deg`, number above 0, at most 45, default `2.5`

```json
"geometry": { "revolve_step_deg": 1 }
```

### 4.2 Azimuthal expansion of the geometry

Only for cylindrical data. Sets which part of the revolution is drawn for the walls and CAD bodies, independently of the isosurfaces. A common choice is the full mode (360) inside walls that are cut open (270), so that you can look inside.

The GUI shows this box only for the system *Cylindrical*.

#### Same sector as the isosurfaces

Uses the sector from the *Coordinates* page. Switch it off to set a separate one.

> **Config:** `geometry.theta_range_deg`, `[start, end]` in degrees or `null`, default `null`

`null` means the same sector as the isosurfaces.

```json
"geometry": { "theta_range_deg": null }
```

#### Rendered sector (°)

The angle that is drawn. 360 draws closed walls, 270 cuts out a quarter, 180 draws one half.

> **Config:** the difference between the two numbers of `geometry.theta_range_deg`

As for the isosurfaces, the config stores the start and the **end** of the sector, not its
size: end = *Starting at θ* + *Rendered sector*. A sector of 270 that starts at 90 is
therefore:

```json
"geometry": { "theta_range_deg": [90, 360] }
```

#### Starting at θ (°)

Where the sector starts. θ = 0 points along +y and θ = 90 along +z. 270 starting at 90 leaves the quarter between +y and +z open, which faces the standard camera.

> **Config:** first number of `geometry.theta_range_deg`, see *Rendered sector*

If you change only the start, change the end by the same amount. A sector of 180 that starts
at 90:

```json
"geometry": { "theta_range_deg": [90, 270] }
```

### 4.3 CAD bodies (STEP)

Adds bodies from CAD files, for example a combustion chamber around the flow. Needs gmsh (`pip install isoblend[step]`).

#### Add STEP file…

Reads `.step`, `.stp`, `.iges`, `.igs` or `.brep`. The coordinates of the CAD file have to match those of the data, apart from the scale. A shift can be set as `offset` in the config file.

> **Config:** `geometry.step`, list with one entry per file, default `[]`
>
> **Config:** `geometry.step[].path`, text, required
>
> **Config:** `geometry.step[].offset`, `[x, y, z]`, default `[0, 0, 0]`

`offset` is in data units and is added after scaling. It can only be set in the config.

```json
"geometry": { "step": [{ "path": "chamber.step", "offset": [0, 0.5, 0] }] }
```

#### Body table

| In the GUI | In the config | Meaning |
|---|---|---|
| **Scale** | `scale` | converts CAD units to data units. 0.001 for a drawing in mm and data in m. For non-dimensional data, divide by the reference length. |
| **Display** | `display` | *Solid*, *Solid + grid*, *Glass* or *Hidden*, as for boundaries. |
| **Opacity** | `alpha` | 1 is opaque, 0 is invisible. |
| **✕** | delete the entry | removes the file from the scene. |

If a body does not appear, the scale is the most common reason: with *Cut the geometry to the sampled box* switched on, everything outside the box is removed.

> **Config:** `geometry.step[].scale`, number, default `1`
>
> **Config:** `geometry.step[].display`, text, default `"glass"`
>
> **Config:** `geometry.step[].alpha`, number from 0 to 1, default `1`

The values of `display` are the same as for boundaries: `"solid"`, `"solid_grid"`, `"glass"`
and `"empty"` (hidden).

```json
"geometry": { "step": [{ "path": "chamber.step", "scale": 0.001, "display": "solid", "alpha": 0.5 }] }
```

#### Only in the config: colour

Colour of the bodies in the file. With `null`, it is light grey, or clear for glass.

> **Config:** `geometry.step[].color`, colour or `null`, default `null`

```json
"geometry": { "step": [{ "path": "chamber.step", "color": [0.7, 0.5, 0.3, 1] }] }
```

#### Only in the config: single bodies

Gives single bodies of the file their own look. The key is the name of the body, which is
printed in the log when you render. The entries have the same keys as those in
`geometry.boundaries`. Bodies that you don't list use the settings of the file.

> **Config:** `geometry.step[].bodies`, one entry per body, default `{}`

```json
"geometry": { "step": [{ "path": "chamber.step", "bodies": { "body 1": { "display": "empty" } } }] }
```

#### Only in the config: mesh size

Largest edge length of the triangles the CAD surfaces are made of, in the units of the file.
Smaller values follow curved surfaces more closely. With `null`, it is chosen automatically.

> **Config:** `geometry.step[].mesh_size`, number or `null`, default `null`

```json
"geometry": { "step": [{ "path": "chamber.step", "mesh_size": 5 }] }
```

### 4.4 Material options

Details of the material of one boundary or CAD file. Which options there are depends on its *Display*; choosing another display starts with the values of that display. The preview does not show them; use *Quick render*.

In the config, `material` belongs to one boundary or to one CAD file. The *Config* lines show
the key of a boundary. For a CAD file, use `geometry.step[].material` with the same names. The
defaults depend on the *Display*. If a display is not named in the *Config* line, it does not
use the option.

#### Object

The boundary or CAD file to edit. Hidden ones are not listed.

> **Config:** `geometry.boundaries.<name>.material`, block, default `{}`
>
> **Config:** `geometry.step[].material`, block, default `{}`

For a boundary and for a CAD file:

```json
"geometry": {
  "boundaries": { "wall": { "display": "solid", "material": { "metallic": 0 } } },
  "step": [{ "path": "chamber.step", "display": "glass", "material": { "ior": 1.0 } }]
}
```

#### Roughness

0 gives sharp, mirror-like reflections, 1 a completely matt surface. For glass, higher values make it look frosted.

> **Config:** `geometry.boundaries.<name>.material.roughness`, number from 0 to 1, default `0.3` for `solid`, `0.3` for `solid_grid`, `0.02` for `glass`

```json
"geometry": { "boundaries": { "wall": { "display": "solid", "material": { "roughness": 0.4 } } } }
```

#### Metallic

1 is metal, which reflects in its own colour, 0 is plastic or paint. For plain matt walls use 0 with a high *Roughness*.

> **Config:** `geometry.boundaries.<name>.material.metallic`, number from 0 to 1, default `0.85` for `solid`, `0.85` for `solid_grid`

```json
"geometry": { "boundaries": { "wall": { "display": "solid", "material": { "metallic": 0 } } } }
```

#### Specular

Strength of the reflections on non-metallic surfaces. 0.5 is typical for plastic.

> **Config:** `geometry.boundaries.<name>.material.specular`, number from 0 to 1, default `0.5` for `solid`, `0.5` for `solid_grid`

```json
"geometry": { "boundaries": { "wall": { "display": "solid", "material": { "specular": 0.3 } } } }
```

#### Brushing

Stretches the reflections along a direction, as on brushed metal. 0 switches it off.

> **Config:** `geometry.boundaries.<name>.material.anisotropy`, number from 0 to 1, default `0.5` for `solid`, `0.5` for `solid_grid`

```json
"geometry": { "boundaries": { "wall": { "display": "solid", "material": { "anisotropy": 0.3 } } } }
```

#### Brushing direction

Turns the brushed reflections. 0 to 1 is one full turn.

> **Config:** `geometry.boundaries.<name>.material.anisotropy_rotation`, number from 0 to 1, default `0` for `solid`, `0` for `solid_grid`

```json
"geometry": { "boundaries": { "wall": { "display": "solid", "material": { "anisotropy_rotation": 0.25 } } } }
```

#### Clear coat

Strength of a thin glossy layer on top, like car paint.

> **Config:** `geometry.boundaries.<name>.material.coat`, number from 0 to 1, default `0` for `solid`, `0` for `solid_grid`, `0` for `glass`

```json
"geometry": { "boundaries": { "wall": { "display": "solid", "material": { "coat": 0.5 } } } }
```

#### Coat roughness

Roughness of that layer. 0 is polished.

> **Config:** `geometry.boundaries.<name>.material.coat_roughness`, number from 0 to 1, default `0.05` for `solid`, `0.05` for `solid_grid`, `0.05` for `glass`

```json
"geometry": { "boundaries": { "wall": { "display": "solid", "material": { "coat_roughness": 0.1 } } } }
```

#### Grid line width

Width of the grid lines as a fraction of the grid spacing (*Solid + grid* only).

> **Config:** `geometry.boundaries.<name>.material.line_width`, number from 0.005 to 0.5, default `0.06` for `solid_grid`

```json
"geometry": { "boundaries": { "wall": { "display": "solid_grid", "material": { "line_width": 0.03 } } } }
```

#### Grid line brightness

Brightness of the grid lines relative to the colour of the surface. 0 is black, 1 makes them invisible (*Solid + grid* only).

> **Config:** `geometry.boundaries.<name>.material.line_brightness`, number from 0 to 1, default `0.35` for `solid_grid`

```json
"geometry": { "boundaries": { "wall": { "display": "solid_grid", "material": { "line_brightness": 0.1 } } } }
```

#### Transmission

How much light passes through the glass. 0 is opaque, 1 is fully clear.

> **Config:** `geometry.boundaries.<name>.material.transmission`, number from 0 to 1, default `1` for `glass`

```json
"geometry": { "boundaries": { "wall": { "display": "glass", "material": { "transmission": 0.9 } } } }
```

#### Refractive index

How strongly the glass bends light. Glass 1.45 to 1.5. At 1 there is no refraction, so the flow behind is not distorted.

> **Config:** `geometry.boundaries.<name>.material.ior`, number from 1 to 3, default `1.45` for `glass`

```json
"geometry": { "boundaries": { "wall": { "display": "glass", "material": { "ior": 1.5 } } } }
```

#### Shadow tint

How much the shadow of the glass takes on its colour. 0 is neutral grey.

> **Config:** `geometry.boundaries.<name>.material.shadow_tint`, number from 0 to 1, default `0.15` for `glass`

```json
"geometry": { "boundaries": { "wall": { "display": "glass", "material": { "shadow_tint": 0.5 } } } }
```

#### Shadow density

Darkness of the shadow of the glass. 0 casts almost no shadow, 1 a black one.

> **Config:** `geometry.boundaries.<name>.material.shadow_density`, number from 0 to 1, default `0` for `glass`

```json
"geometry": { "boundaries": { "wall": { "display": "glass", "material": { "shadow_density": 0.2 } } } }
```

#### Reset

Restores the original values of the display for this object.

> **Config:** no key of its own. Delete `material` from the entry of the object.

#### Apply to all with this display

Copies the values to all objects with the same display.

> **Config:** no key of its own. The button copies `material` to the other objects.

#### Only in the config: roughness of the boundary

An older way to set *Roughness*. If `material.roughness` is set too, that value is used.

> **Config:** `geometry.boundaries.<name>.roughness`, number or `null`, default `null`

```json
"geometry": { "boundaries": { "wall": { "roughness": 0.5 } } }
```

---

## 5. Animation

This page is stored in the block `animation`. For example:

```json
"animation": {
  "frames": 60,
  "periods": 1,
  "fps": 25,
  "omega": null,
  "phase_reference": "auto",
  "phase_offset_deg": 0
}
```

### 5.1 Time

The field is evaluated as q(x, t) = Re[Q e^{−iωt}] at evenly spaced times. Static scenes (ω = 0, real data or only magnitudes) always give a single image.

#### Frames

Number of images. 1 renders a single picture. With whole periods the video loops without a jump, because the last frame ends just before the first one would repeat.

> **Config:** `animation.frames`, whole number, at least 1, default `100`

```json
"animation": { "frames": 60 }
```

#### Periods

Number of oscillation periods T = 2π/ω that are shown over all frames.

> **Config:** `animation.periods`, number above 0, default `1`

```json
"animation": { "periods": 2 }
```

#### Frames per second

Playback speed of the video. The duration is frames divided by frames per second: 60 frames at 25 fps last 2.4 s. It does not change the images.

> **Config:** `animation.fps`, whole number, default `25`

```json
"animation": { "fps": 30 }
```

#### ω override

Angular frequency used for all layers. Empty: the frequency of the first layer's source.

> **Config:** `animation.omega`, number or `null`, default `null`

```json
"animation": { "omega": 1.5 }
```

### 5.2 Phase

#### Reference

Sets the instant that is shown at t = 0.

| In the GUI | In the config | Meaning |
|---|---|---|
| **first layer peaks at t = 0** | `"auto"` | turns the phase so that the field of the first layer has its largest positive value at the first frame. All complex sources are turned by the same angle, so the phase between response and forcing is kept. |
| **phase of the file** | `"none"` | uses the phase as stored in the file. The phase of an eigenmode is arbitrary. |

> **Config:** `animation.phase_reference`, text, default `"auto"`

```json
"animation": { "phase_reference": "none" }
```

#### Offset (°)

Additional phase shift in degrees. 90 shifts by a quarter period and 180 swaps the positive and negative surfaces. Useful for choosing the instant of a single image.

> **Config:** `animation.phase_offset_deg`, number in degrees, default `0`

```json
"animation": { "phase_offset_deg": 90 }
```

---

## 6. Camera & light

This page is stored in three blocks: `camera` (section 6.1), `lighting` (section 6.2) and
`surfaces` (section 6.3). For example:

```json
"camera": {
  "up_axis": "y",
  "rotation_deg": [15, 15, 0],
  "fov_deg": 30,
  "fit": "scene",
  "margin": 1.05
},
"lighting": {
  "preset": "studio",
  "intensity": 1.0,
  "world_strength": 0.45,
  "background": [1, 1, 1, 1]
},
"surfaces": {
  "gradient_normals": true,
  "smooth_iterations": 0
}
```

### 6.1 Camera

Every change is shown in the preview immediately. The preview shows the full rendered image, plus some extra space at the top and bottom or at the sides, because its shape differs from that of the image. You can turn the preview with the mouse without changing the render; *Show Render view* below the preview returns to the render camera, and *Use this view as Render view* renders from the view you see. As long as the two differ, a red warning is shown next to these buttons. The automatic camera follows the scene, so the warning also appears when, for example, a new level changes the size of the isosurfaces.

#### View

Sets the rotation to a common view. *Standard* turns the scene by 15° about y and 15° about x, so that you see it slightly from above and from the left. *Front* looks straight along z, with x to the right and y up.

> **Config:** no key of its own. The choice sets `camera.rotation_deg`:

| In the GUI | `rotation_deg` in the config |
|---|---|
| Standard | `[15, 15, 0]` |
| Front | `[0, 0, 0]` |
| From above | `[90, 0, 0]` |
| From below | `[-90, 0, 0]` |
| From the left | `[0, 90, 0]` |
| From the right | `[0, -90, 0]` |
| From behind | `[0, 180, 0]` |

#### Rotation x, y, z (°)

Turns the scene about the axes of the image: x points right, y up and z towards the camera. Positive angles turn counter-clockwise when the axis points at you.

- **x**: tilts the scene. Positive values show it from above.
- **y**: turns it sideways. Positive values show its left side.
- **z**: rolls the image.

y is applied first, then x, then z.

> **Config:** `camera.rotation_deg`, `[x, y, z]` in degrees, default `[15, 15, 0]`

In the config, the rotation applies only to the automatic camera. It has no effect if
`camera.location` is set.

```json
"camera": { "rotation_deg": [30, -20, 0] }
```

#### Up in the image

The coordinate axis of the data that points upwards when the rotation is 0. With y, x points right and z towards the camera. With z, x points right and y away from the camera. With x, y points right and z away from the camera.

> **Config:** `camera.up_axis`, `"x"`, `"y"` or `"z"`, default `"y"`

```json
"camera": { "up_axis": "z" }
```

#### Projection

| In the GUI | In the config | Meaning |
|---|---|---|
| **perspective** | `false` | distant parts look smaller, as with a real camera. |
| **orthographic** | `true` | parallel lines stay parallel and sizes do not depend on the distance. Suited to technical figures. |

> **Config:** `camera.orthographic`, `true` or `false`, default `false`

```json
"camera": { "orthographic": true }
```

#### Field of view (°)

Perspective only. Opening angle along the longer side of the image. Small values (20 to 30) look like a telephoto lens, large values exaggerate depth. The automatic camera adjusts its distance.

> **Config:** `camera.fov_deg`, number between 0 and 180, default `30`

```json
"camera": { "fov_deg": 25 }
```

#### Visible width

Orthographic only. Length in data units that fits along the longer side of the image. Empty: chosen so that the scene fits.

> **Config:** `camera.ortho_scale`, number or `null`, default `null`

```json
"camera": { "orthographic": true, "ortho_scale": 12 }
```

#### Fit

What the automatic camera brings into view:

| In the GUI | In the config | Meaning |
|---|---|---|
| **isosurfaces + geometry** | `"scene"` | everything that is visible. |
| **isosurfaces** | `"surfaces"` | only the isosurfaces. Large walls may run out of the image. |
| **whole data box** | `"data"` | the complete sampled box. The view then stays the same when you change levels. |

> **Config:** `camera.fit`, text, default `"scene"`

```json
"camera": { "fit": "data" }
```

#### Margin

Space around the scene for the automatic camera. 1 fits it exactly, 1.05 leaves 5 %.

> **Config:** `camera.margin`, number above 0, default `1.05`

```json
"camera": { "margin": 1.2 }
```

#### Position x, y, z

Position of the camera in data coordinates. Empty: automatic, the grey numbers show the current value. With a fixed position, *Fit* and *Margin* no longer move the camera, and a rotation moves it around the point it looks at.

> **Config:** `camera.location`, `[x, y, z]` or `null`, default `null`

In the config, give all three numbers or `null`.

```json
"camera": { "location": [5, 4, 12] }
```

#### Look at x, y, z

The point in the centre of the image. Empty: the centre of the scene.

> **Config:** `camera.target`, `[x, y, z]` or `null`, default `null`

```json
"camera": { "target": [2, 0, 0] }
```

#### Use the preview's view

Takes over direction, distance and projection currently shown in the preview as a fixed position.

> **Config:** no key of its own. The button fills in the position and direction of the camera in the block `camera`.

#### Standard view

Returns to the automatic position with the standard rotation. Projection, field of view, fit and margin are kept.

> **Config:** no key of its own. Delete the keys for position and direction from the block `camera`, such as `location`, `target`, `up` and `rotation_deg`.

#### Only in the config: upward direction

The direction that points up in the image, as a vector in data coordinates. It is used with a
fixed position (`location`) or with `view_direction`. With `null`, it is the axis chosen under
*Up in the image*.

> **Config:** `camera.up`, `[x, y, z]` or `null`, default `null`

```json
"camera": { "location": [5, 4, 12], "up": [0, 1, 0] }
```

#### Only in the config: view direction

Direction from the scene towards the camera, as a vector in data coordinates. It replaces
`rotation_deg` for the automatic camera.

> **Config:** `camera.view_direction`, `[x, y, z]` or `null`, default `null`

```json
"camera": { "view_direction": [1, 1, 2] }
```

#### Only in the config: rotation as in Blender

Rotation of the camera in degrees, as shown in Blender (XYZ Euler angles). It replaces the
direction given by the other settings, but not the position.

> **Config:** `camera.rotation_euler_deg`, `[x, y, z]` or `null`, default `null`

```json
"camera": { "rotation_euler_deg": [75, 0, 15] }
```

### 6.2 Light

The preview does not show the light. Use *Quick render* to judge it.

#### Rig

| In the GUI | In the config | Meaning |
|---|---|---|
| **studio (key, fill, rim)** | `"studio"` | three soft lights that are placed relative to the camera, for good contrast from any direction. |
| **none** | `"none"` | only the light of the surroundings and lights defined in the config file under `lights`. |

> **Config:** `lighting.preset`, text, default `"studio"`

```json
"lighting": { "preset": "none" }
```

#### Intensity

Brightness of the studio lights. 1 is the default, 0 switches them off.

> **Config:** `lighting.intensity`, number, default `1`

```json
"lighting": { "intensity": 1.5 }
```

#### Sky gradient world

Light from the surroundings varies from ground to sky, which gives surfaces more depth and livelier reflections. Switched off, it comes evenly from all sides.

> **Config:** `lighting.world_gradient`, `true` or `false`, default `true`

```json
"lighting": { "world_gradient": false }
```

#### World strength

Brightness of the light from the surroundings. Higher values soften the shadows.

> **Config:** `lighting.world_strength`, number, default `0.45`

```json
"lighting": { "world_strength": 0.8 }
```

#### Background

Colour behind the scene. It does not influence the light. *Transparent background* on the *Render* page removes it.

> **Config:** `lighting.background`, colour or `null`, default `[1, 1, 1, 1]`

With `null`, the image shows the surroundings that light the scene, for example the sky
gradient. `null` can only be set in the config.

```json
"lighting": { "background": [0.05, 0.05, 0.08, 1] }
```

#### Only in the config: own lights

Additional lights, as a list. Each one needs a `location`. All other keys are optional:

| Key | Meaning |
|---|---|
| `type` | `"AREA"` (default), `"POINT"`, `"SPOT"` or `"SUN"` |
| `location` | position in data coordinates |
| `target` | the point the light shines at, in data coordinates |
| `energy` | brightness as in Blender, default 100: in watts, for `"SUN"` in W/m² |
| `size` | size of the light, larger values give softer shadows; for `"SUN"` an angle in degrees |
| `color` | `[red, green, blue]`, default white |
| `shadow` | `true` (default) or `false` |

> **Config:** `lighting.lights`, list, default `[]`

```json
"lighting": {
  "lights": [
    { "type": "AREA", "location": [5, 8, 5], "target": [0, 0, 0], "energy": 500, "size": 2 }
  ]
}
```

#### Only in the config: colours of the surroundings

The colours of the light from the surroundings. With *Sky gradient world* switched on, it changes
from `ground_color` at the bottom through `horizon_color` to `zenith_color` at the top. Switched
off, it is `world_color` on all sides.

> **Config:** `lighting.ground_color`, colour, default `[0.35, 0.37, 0.4, 1]`
>
> **Config:** `lighting.horizon_color`, colour, default `[1, 1, 1, 1]`
>
> **Config:** `lighting.zenith_color`, colour, default `[0.62, 0.72, 0.85, 1]`
>
> **Config:** `lighting.world_color`, colour, default `[0.8, 0.8, 0.8, 1]`

```json
"lighting": { "zenith_color": [0.4, 0.6, 0.9, 1] }
```

### 6.3 Isosurface meshes

Fine-tuning of the surfaces in Blender. The smoothing and subdivision set here do not show in the preview.

#### Field-gradient normals (smoother)

Computes the shading from the gradient of the field instead of from the triangles. Looks smoother without changing the shape. Not used for cylindrical data.

> **Config:** `surfaces.gradient_normals`, `true` or `false`, default `true`

```json
"surfaces": { "gradient_normals": false }
```

#### Smoothing iterations

How often the surface is smoothed. 0 switches it off. Try 5 to 20 against visible steps. If the field itself is noisy, *Pre-smoothing* on the *Coordinates* page works better.

> **Config:** `surfaces.smooth_iterations`, whole number, at least 0, default `0`

```json
"surfaces": { "smooth_iterations": 10 }
```

#### Smoothing

| In the GUI | In the config | Meaning |
|---|---|---|
| **laplacian** | `"laplacian"` | largely keeps the volume of the surface. |
| **smooth** | `"smooth"` | stronger, but shrinks thin structures slightly. |

> **Config:** `surfaces.smooth_type`, text, default `"laplacian"`

```json
"surfaces": { "smooth_type": "smooth", "smooth_iterations": 10 }
```

#### Subdivision

Splits every triangle for rounder surfaces. Each step takes about four times the memory, so a higher sampling resolution is often the better choice.

> **Config:** `surfaces.subdivision_levels`, whole number, at least 0, default `0`

```json
"surfaces": { "subdivision_levels": 1 }
```

#### Only in the config: smoothing factor

Strength of each smoothing iteration.

> **Config:** `surfaces.smooth_factor`, number, default `0.5`

```json
"surfaces": { "smooth_iterations": 10, "smooth_factor": 0.3 }
```

---

## 7. Render

This page is stored in two blocks: `render` (section 7.1) and `output` (section 7.2). For
example:

```json
"render": {
  "engine": "CYCLES",
  "samples": 128,
  "resolution": [1920, 1080],
  "device": "auto",
  "denoise": true
},
"output": {
  "dir": "output",
  "name": "my_mode",
  "video": true
}
```

### 7.1 Blender

*Quick render* uses at most 16 samples, half the resolution and at most 12 frames of these settings.

#### Engine

| In the GUI | In the config | Meaning |
|---|---|---|
| **Cycles (ray tracing)** | `"CYCLES"` | best quality, with correct glass, reflections and shadows. |
| **EEVEE (fast)** | `"EEVEE"` | much faster, with simplified glass and shadows. |
| **Workbench (draft)** | `"WORKBENCH"` | plain shading without real light, to check the layout only. |

> **Config:** `render.engine`, text, default `"CYCLES"`

```json
"render": { "engine": "EEVEE" }
```

#### Samples

Rays per pixel. More samples give less noise and take proportionally longer. With *Denoise*, 64 to 128 are usually enough; use 256 or more for glass and water.

> **Config:** `render.samples`, whole number, at least 1, default `128`

```json
"render": { "samples": 256 }
```

#### Resolution

Width and height of the image in pixels.

> **Config:** `render.resolution`, `[width, height]`, each at least 16, default `[1920, 1080]`

```json
"render": { "resolution": [3840, 2160] }
```

#### Device

| In the GUI | In the config | Meaning |
|---|---|---|
| **auto (GPU if available)** | `"auto"` | uses a supported graphics card (NVIDIA, AMD, Intel or Apple), otherwise the processor. |
| **GPU** | `"GPU"` | like *auto*, with a note in the log if no graphics card is found. |
| **CPU** | `"CPU"` | always the processor. Slower, but not limited by the memory of the graphics card. |

Only used by Cycles.

> **Config:** `render.device`, text, default `"auto"`

```json
"render": { "device": "CPU" }
```

#### Denoise

Removes the remaining noise after rendering. With very few samples fine details can look smeared. Only used by Cycles.

> **Config:** `render.denoise`, `true` or `false`, default `true`

```json
"render": { "denoise": false }
```

#### Transparent background (PNG alpha)

The images get a transparent background for slides and posters. Videos cannot be transparent and show white instead.

> **Config:** `render.transparent_background`, `true` or `false`, default `false`

```json
"render": { "transparent_background": true }
```

#### Colour

How brightness is converted to the colours of the image.

| In the GUI | In the config | Meaning |
|---|---|---|
| **Standard** | `"Standard"` | colours as chosen, and a white background stays white. |
| **AgX** | `"AgX"` | softer highlights and less saturated colours. Good for bright, glossy scenes. |
| **Filmic** | `"Filmic"` | the older variant of AgX. |

> **Config:** `render.view_transform`, text, default `"Standard"`

```json
"render": { "view_transform": "AgX" }
```

#### Exposure

Brightens or darkens the whole image, including the background. +1 doubles the brightness and −1 halves it.

> **Config:** `render.exposure`, number, default `0`

```json
"render": { "exposure": 0.5 }
```

#### Blender

The Blender version that was found on this computer (hold the mouse over it to see the path). Another one can be selected with the environment variable `ISOBLEND_BLENDER`.

> **Config:** not stored in the config.

#### Only in the config: look

Contrast setting of Blender that is added to *Colour*, for example `"Medium High Contrast"`. Which
ones there are depends on *Colour*. If it is not available, the log says so.

> **Config:** `render.look`, text, default `"None"`

```json
"render": { "view_transform": "AgX", "look": "Medium High Contrast" }
```

#### Only in the config: light bounces

How often a light ray is followed: in total, through glass and water, and through surfaces with an
opacity below 1. Raise them if stacked transparent surfaces look too dark. With `null`, the values
of Blender are used. Only used by Cycles.

> **Config:** `render.max_bounces`, whole number or `null`, default `null`
>
> **Config:** `render.transmission_bounces`, whole number or `null`, default `null`
>
> **Config:** `render.transparent_max_bounces`, whole number or `null`, default `null`

```json
"render": { "max_bounces": 24, "transmission_bounces": 24, "transparent_max_bounces": 32 }
```

### 7.2 Output

#### Folder

Where the results are saved. Every render creates its own folder `<name>_<date>_<time>`, so nothing is overwritten. It holds the images and the `config.json` they were made with.

> **Config:** `output.dir`, text, default `"output"`

Relative paths are relative to the config file. A single image and its config are
saved directly in `output.dir`. Its own folder stays only if you also save the Blender scene.

```json
"output": { "dir": "renders" }
```

#### Name

First part of the names of folder and video.

> **Config:** `output.name`, text or `null`, default `null`

`null` means the name of the config file.

```json
"output": { "name": "my_mode" }
```

#### Make a video (ffmpeg)

Combines the images into an `.mp4` next to the folder. Needs ffmpeg and more than one frame. The single images are kept.

> **Config:** `output.video`, `true` or `false`, default `true`

```json
"output": { "video": false }
```

#### Save the Blender scene (.blend)

Saves the scene of the first frame as `scene.blend` to edit it in Blender by hand.

> **Config:** `output.save_blend`, `true` or `false`, default `false`

```json
"output": { "save_blend": true }
```

#### Only in the config: path of ffmpeg

Name or path of the ffmpeg program, if it is not found by itself.

> **Config:** `output.ffmpeg`, text, default `"ffmpeg"`

```json
"output": { "ffmpeg": "C:/Tools/ffmpeg/bin/ffmpeg.exe" }
```
