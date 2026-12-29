<!--
Help texts of the isoblend GUI. This is the only place where they are kept.

  # Page                    a page of the GUI
  ## Card title {#key}      one box; its "?" button shows everything below
  ### Option                one entry of the box, named as in the GUI

Edit the texts freely; the GUI reads the file again at every click on "?".
Keep the {#key} of each box: the GUI finds the text by it (see card("...", "key")
in src/isoblend/gui/pages.py). `pytest tests/test_help.py` reports options
without a text.

docs/USER_GUIDE.md repeats these texts: change them there too.
`pytest tests/test_user_guide.py` reports differences.
-->

# Data

## Sources {#sources}

The data files used in this scene. Each source has a name, and every isosurface layer picks one source by that name. Most scenes need one source; a resolvent pair uses two (`response` and `forcing`).

### Add…

Adds another data file: FELiCS `.xmf` / `.xdmf` or `.h5`, or `.vtu` (2D or 3D, real or complex). A new source draws nothing until an isosurface layer uses it.

### Rename…

Changes the name. Layers that use the source follow.

### Remove

Takes the source out of the scene. The file itself is not touched. The last source cannot be removed.

### Add resolvent forcing

Shown when there is a `response` but no `forcing`. Loads the matching forcing file (same ω and gain number) and adds a layer for it. If the file is not found next to the response, you are asked for it.

## Selected source {#selected-source}

Settings of the source marked in the list above.

### File

Path of the data file. Relative paths are relative to the config file.

### Format

- **auto**: chosen from the file extension. Right in almost all cases.
- **xdmf**: `.xmf` / `.xdmf` with its `.h5` files, as written by FELiCS.
- **felics_h5**: older FELiCS `.h5` files without an `.xmf`.
- **vtu**: VTK unstructured grid. Fields named `name_real` and `name_imag` are combined into one complex field.

### ω override

Angular frequency of this source. Empty: taken from the file (FELiCS file name or metadata), or 0 if there is none. Only the real part of ω is animated; growth and decay are not shown.

### Information line

Dimension, number of points, ω, extent and fields of the file. `(c)` marks complex fields, which can be animated.

## Half-domain symmetry {#symmetry}

For data that was computed on only one half of the domain. The missing half is added as a mirror image before anything else happens. If your data covers the full domain, leave this at *nothing*. The geometry is mirrored across the same plane. If a CAD body already covers both halves, only its half on the side of the data is used.

### Mirror across

The plane that separates the two halves:

- **nothing**: the data covers the full domain.
- **y–z plane (x = const)**: mirrors left and right along x.
- **x–z plane (y = const)**: mirrors along y.
- **x–y plane (z = const)**: mirrors along z. Only for 3D data.

For cylindrical data only x = const is offered, because the azimuthal expansion already covers all directions around the axis.

### The plane is a

How the fields continue on the other side. This has to match the boundary condition used in the simulation.

- **symmetry plane**: pressure, temperature and the velocity components parallel to the plane are copied. The velocity component normal to the plane changes sign.
- **antisymmetry plane**: the opposite. The normal component is copied and everything else changes sign.

The normal component is `ux` / `u` for a plane x = const, `uy` / `ur` / `v` for y = const and `uz` / `w` for z = const, or the matching column of a vector field. If your fields have other names, set `normal_components` in the config file.

### Apply to all sources

Shown when there is more than one source. Switched on, all sources are mirrored in the same way, for example a resolvent response and its forcing. Switch it off to give the selected source its own setting, for example when a symmetric mean flow is shown together with an antisymmetric mode.

### Position

Where the plane lies:

- **minimum of the data** or **maximum of the data**: the plane is that edge of the data. This is the usual case.
- **a value**: any coordinate. The line below warns you if the plane cuts through the data (the halves overlap) or does not touch it (a gap remains).

# Coordinates

## Coordinate system {#coordinate-system}

### System

How the data is turned into a 3D field. For FELiCS results this is filled in from the settings file.

- **Cartesian 3D (3D data)**: the data already is three-dimensional and is used as it is.
- **Cartesian 2D × e^{iβz}**: a 2D field in (x, y) that is continued periodically in the spanwise direction z with the wavenumber β.
- **Cylindrical (x, r) × e^{imθ}**: a 2D field in the meridional plane (x along the axis, r outwards) that is continued around the axis with the azimuthal wavenumber m. In 3D, y = r cos θ and z = r sin θ.

## Spanwise expansion (Cartesian 2D) {#spanwise-expansion}

Continues the 2D field in the z direction.

### Wavenumber β

Spanwise wavenumber; the wavelength is 2π/β. In a FELiCS settings file this is `m`. With β = 0 the field does not change along z, and a z range is required.

### Wave

- **travelling e^{iβz}**: one oblique wave. During the animation the structures also move along z.
- **standing cos βz**: the sum of the waves +β and −β. The structures stay in place along z. The spanwise velocity (`uz`, `w`) follows i sin βz instead of cos βz.

### Periods in z

Length of the domain in z as a number of wavelengths 2π/β.

### …or z range

Start and end of the domain in z in the units of the data. If both are filled in, they replace *Periods in z*.

## Azimuthal expansion (cylindrical) {#azimuthal-expansion}

Continues the (x, r) field around the x axis.

### Azimuthal m

Azimuthal wavenumber. m = 0 is axisymmetric, m = ±1 a single helix, m = ±2 a double helix. The sign sets the direction of rotation.

### Rendered sector (°)

The angle that is drawn. 360 draws the full revolution, 270 cuts out a quarter so that the inside is visible, 180 draws one half. This applies to the isosurfaces. The walls can show a different sector, see *Azimuthal expansion of the geometry* on the *Geometry* page.

### Starting at θ (°)

Where the sector starts. θ = 0 points along +y and θ = 90 along +z. A cut-out between 0 and 90 (sector 270, start 90) faces the standard camera.

## Sampling grid {#sampling-grid}

The field is interpolated onto a regular grid, and the isosurfaces are computed on that grid.

### Resolution

Number of grid points per direction: (x, y, z), or (x, r, θ) for cylindrical data. More points give finer surfaces and need more memory and time. Doubling all three takes eight times the memory. Raise it if surfaces look faceted. The preview uses a fraction of this resolution, which you choose below the preview.

### Crop x

Range of the domain that is used, in data units. An empty field means the limit of the data. The extent of the data is shown next to the fields; it includes a mirrored half and the spanwise expansion. The geometry is cut to the same box if that is switched on under *Geometry*. A smaller box with the same resolution resolves finer details.

### Crop y

As *Crop x*, for the y direction.

### Crop z

As *Crop x*, for the z direction.

### Crop r

As *Crop x*, for the radial direction of cylindrical data.

### Crop to isosurfaces

Sets the crop to the box around the isosurfaces shown in the preview. All frames of the animation count, so that nothing is cut off while the surfaces move. The grid points are then used only where there is something to see, which gives finer surfaces.

- **margin**: space added on every side, in percent of the size of the isosurfaces in that direction. A limit that would lie outside the data stays empty.

Walls are cut to the same box unless *Cut the geometry to the sampled box* is switched off on the *Geometry* page. If you lower a level afterwards, the surfaces grow: use *Reset crop to data* first, then crop again.

### Reset crop to data

Clears all crop limits.

### Hole mask factor

Decides where the grid lies outside the data, for example inside a body. Unstructured data is bridged only over gaps smaller than this factor times the local mesh spacing.

- **Too large**: surfaces grow into bodies or across concave outlines.
- **Too small**: holes appear in coarse parts of the mesh.

2 suits most meshes. The setting has no effect on data that already lies on a regular grid.

### Pre-smoothing (voxels)

Width of a Gaussian filter applied to the field before the surfaces are computed, in grid cells. 0 switches it off. Values around 0.5 to 1 remove staircase patterns and noise, but also lower sharp peaks slightly.

# Isosurfaces

## Layers {#layers}

Each layer draws one quantity of one source at one or more levels. All layers are drawn together, for example a resolvent response and its forcing in different colours. The boxes below edit the layer marked in the list.

The first layer is special: it sets the phase reference and the frequency of the animation, and its source provides the outline of the geometry when no mesh is given.

### Add

New layer with the first field of the first source.

### Duplicate

Copy of the marked layer, for example to show the same field at a second level with a lower opacity.

### Remove

Deletes the marked layer. The last layer cannot be removed.

### ↑ and ↓

Change the order, and with it which layer comes first.

## Quantity {#quantity}

What the surfaces are drawn from. Q is the complex amplitude and q(x, t) = Re[Q e^{−iωt}] the field at time t.

### Source

One of the sources from the *Data* page.

### Field

The variable, for example `ux` or `p`.

### Component

Only for vector fields: one component, or the magnitude of the vector (real fields only).

### Show

- **Real part**: the physical field q(x, t) at each instant. The usual choice.
- **Imaginary part**: the same wave a quarter period earlier.
- **Magnitude**: |Q|, the envelope of the oscillation. Does not change in time, so a layer with a magnitude stands still.
- **Phase**: the phase angle between −π and π. The jump from π to −π appears as an additional surface.
- **cos(phase)**: cosine of the phase, between −1 and 1. Shows wave fronts without that jump and independently of the amplitude.

## Levels {#levels}

### Surfaces

- **± pair**: two surfaces at +level and −level, in two colours. The usual choice for oscillating fields.
- **single**: one surface at the given level. Suited to magnitudes and mean fields.
- **several levels**: one surface per level, each with its own colour. Add a minus sign for negative levels.

### Level(s)

The value or values, separated by commas, for example `0.1, 0.3, 0.5`. *single* takes exactly one value. Lower levels give larger surfaces. If a level is above the largest value of the field, nothing is drawn.

### Scale

- **relative to the maximum**: the level is multiplied by the normalisation below. 0.2 means 20 % of the peak.
- **absolute value**: the level is in the units of the field. Use this to compare different cases at the same level.

### Normalisation

Only used for relative levels.

- **max**: largest |Q| in the sampled box, which is the peak over a full period. Cropping can change it.
- **median**: median of |Q| inside the data. Useful if a few points have extreme values. Levels are then usually greater than 1.

For the phase the normalisation is always π, and for cos(phase) it is 1. The line below shows the current value.

## Look {#look}

Appearance of the surfaces in the render. The preview shows colours and opacity, but not the material.

### Colours

Click a field to choose a colour. A ± pair has one for the positive and one for the negative surface, *several levels* has one per level.

### Opacity

1 is opaque, 0 is invisible. Values below 1 let surfaces behind shine through.

### Material

- **default**: slightly glossy, opaque plastic. Clear shapes and the fastest to render.
- **brushed_glass**: tinted, frosted glass with fine streaks.
- **water**: clear water with a coloured rim. It has its own colour, so the colours above have no effect.

Glass and water need more samples and look best with Cycles. Choosing a material sets all *Material options* to the values of that material.

## Material options {#material-options}

Details of the chosen material for the marked layer. Only the options that the material uses are shown. The preview does not show them; use *Quick render*.

### Water colour

Colour of the water itself (water only).

### Roughness

0 gives sharp, mirror-like reflections, 1 a completely matt surface. For glass, higher values make it look frosted.

### Metallic

0 is plastic or paint, 1 is metal, which reflects in its own colour.

### Specular

Strength of the reflections on non-metallic surfaces. 0.5 is typical for plastic.

### Transmission

How much light passes through. 0 is opaque, 1 is fully clear.

### Refractive index

How strongly light is bent. Water 1.33, glass 1.45 to 1.5, diamond 2.4. At 1 there is no refraction.

### Brushing

Stretches the reflections along a direction, as on brushed metal. 0 switches it off.

### Brushing direction

Turns the brushed reflections. 0 to 1 is one full turn.

### Clear coat

Strength of a thin glossy layer on top, like car paint.

### Coat roughness

Roughness of that layer. 0 is polished.

### Rim colour

Colour at the edges, where the surface is seen at a flat angle (water only).

### Rim strength

How strongly the rim colour covers the water. 0 switches the rim off.

### Rim width

Low values keep the rim colour at the very edge, high values spread it inwards.

### Thin film (nm)

Thickness of an oil-like film that produces rainbow colours. 0 switches it off, 300 to 600 is clearly visible.

### Shadow tint

How much the shadow takes on the colour of the surface. 0 is neutral grey.

### Shadow density

Darkness of the shadow. 0 casts no shadow, 1 a black one.

### Reset to preset

Restores the original values of the material.

# Geometry

## Boundaries {#boundaries}

Walls and bodies shown together with the isosurfaces. Boundaries of a 2D mesh are extruded along z or revolved around the axis, depending on the coordinate system.

### Mesh

Mesh file with named or numbered boundaries (gmsh `.msh` with physical groups). For FELiCS cases it is filled in from the settings. Without a mesh, the outline of the data can be used instead.

### Names

FELiCS `boundaries.json`, which gives the boundary numbers their names. Optional.

### No mesh: use the outline of the data

Derives the boundaries from the edge of the data. Bodies inside the domain are found as separate boundaries. Has no effect if a mesh is given.

### Cut the geometry to the sampled box

Cuts off everything outside the box of the sampling grid. Switched off, walls can extend beyond the isosurfaces.

### Boundary table

One row per boundary. **Elements** is the number of mesh elements.

**Display:**

- **Solid**: closed grey surface.
- **Solid + grid**: metallic surface with grid lines, which helps to judge sizes.
- **Glass**: transparent, so that the flow behind stays visible.
- **Hidden**: not drawn.

Walls and bodies start as *Solid*. Inlets, outlets, far-field, symmetry and unknown boundaries start as *Hidden*.

**Colour** and **Opacity** apply to that boundary only.

### Grid spacing

Distance of the grid lines of *Solid + grid* in data units. Empty: a round value that fits the size of the scene.

## Azimuthal expansion of the geometry {#geometry-expansion}

Only for cylindrical data. Sets which part of the revolution is drawn for the walls and CAD bodies, independently of the isosurfaces. A common choice is the full mode (360) inside walls that are cut open (270), so that you can look inside.

### Same sector as the isosurfaces

Uses the sector from the *Coordinates* page. Switch it off to set a separate one.

### Rendered sector (°)

The angle that is drawn. 360 draws closed walls, 270 cuts out a quarter, 180 draws one half.

### Starting at θ (°)

Where the sector starts. θ = 0 points along +y and θ = 90 along +z. 270 starting at 90 leaves the quarter between +y and +z open, which faces the standard camera.

## CAD bodies (STEP) {#cad-bodies}

Adds bodies from CAD files, for example a combustion chamber around the flow. Needs gmsh (`pip install isoblend[step]`).

### Add STEP file…

Reads `.step`, `.stp`, `.iges`, `.igs` or `.brep`. The coordinates of the CAD file have to match those of the data, apart from the scale. A shift can be set as `offset` in the config file.

### Body table

- **Scale**: converts CAD units to data units. 0.001 for a drawing in mm and data in m. For non-dimensional data, divide by the reference length.
- **Display**: *Solid*, *Solid + grid*, *Glass* or *Hidden*, as for boundaries.
- **Opacity**: 1 is opaque, 0 is invisible.
- **✕**: removes the file from the scene.

If a body does not appear, the scale is the most common reason: with *Cut the geometry to the sampled box* switched on, everything outside the box is removed.

## Material options {#geometry-material}

Details of the material of one boundary or CAD file. Which options there are depends on its *Display*; choosing another display starts with the values of that display. The preview does not show them; use *Quick render*.

### Object

The boundary or CAD file to edit. Hidden ones are not listed.

### Roughness

0 gives sharp, mirror-like reflections, 1 a completely matt surface. For glass, higher values make it look frosted.

### Metallic

1 is metal, which reflects in its own colour, 0 is plastic or paint. For plain matt walls use 0 with a high *Roughness*.

### Specular

Strength of the reflections on non-metallic surfaces. 0.5 is typical for plastic.

### Brushing

Stretches the reflections along a direction, as on brushed metal. 0 switches it off.

### Brushing direction

Turns the brushed reflections. 0 to 1 is one full turn.

### Clear coat

Strength of a thin glossy layer on top, like car paint.

### Coat roughness

Roughness of that layer. 0 is polished.

### Grid line width

Width of the grid lines as a fraction of the grid spacing (*Solid + grid* only).

### Grid line brightness

Brightness of the grid lines relative to the colour of the surface. 0 is black, 1 makes them invisible (*Solid + grid* only).

### Transmission

How much light passes through the glass. 0 is opaque, 1 is fully clear.

### Refractive index

How strongly the glass bends light. Glass 1.45 to 1.5. At 1 there is no refraction, so the flow behind is not distorted.

### Shadow tint

How much the shadow of the glass takes on its colour. 0 is neutral grey.

### Shadow density

Darkness of the shadow of the glass. 0 casts almost no shadow, 1 a black one.

### Reset

Restores the original values of the display for this object.

### Apply to all with this display

Copies the values to all objects with the same display.

# Animation

## Time {#time}

The field is evaluated as q(x, t) = Re[Q e^{−iωt}] at evenly spaced times. Static scenes (ω = 0, real data or only magnitudes) always give a single image.

### Frames

Number of images. 1 renders a single picture. With whole periods the video loops without a jump, because the last frame ends just before the first one would repeat.

### Periods

Number of oscillation periods T = 2π/ω that are shown over all frames.

### Frames per second

Playback speed of the video. The duration is frames divided by frames per second: 60 frames at 25 fps last 2.4 s. It does not change the images.

### ω override

Angular frequency used for all layers. Empty: the frequency of the first layer's source.

## Phase {#phase}

### Reference

Sets the instant that is shown at t = 0.

- **first layer peaks at t = 0**: turns the phase so that the field of the first layer has its largest positive value at the first frame. All complex sources are turned by the same angle, so the phase between response and forcing is kept.
- **phase of the file**: uses the phase as stored in the file. The phase of an eigenmode is arbitrary.

### Offset (°)

Additional phase shift in degrees. 90 shifts by a quarter period and 180 swaps the positive and negative surfaces. Useful for choosing the instant of a single image.

# Camera & light

## Camera {#camera}

Every change is shown in the preview immediately. The preview shows the full rendered image, plus some extra space at the top and bottom or at the sides, because its shape differs from that of the image. You can turn the preview with the mouse without changing the render; *Show Render view* below the preview returns to the render camera, and *Use this view as Render view* renders from the view you see. As long as the two differ, a red warning is shown next to these buttons. The automatic camera follows the scene, so the warning also appears when, for example, a new level changes the size of the isosurfaces.

### View

Sets the rotation to a common view. *Standard* turns the scene by 15° about y and 15° about x, so that you see it slightly from above and from the left. *Front* looks straight along z, with x to the right and y up.

### Rotation x, y, z (°)

Turns the scene about the axes of the image: x points right, y up and z towards the camera. Positive angles turn counter-clockwise when the axis points at you.

- **x**: tilts the scene. Positive values show it from above.
- **y**: turns it sideways. Positive values show its left side.
- **z**: rolls the image.

y is applied first, then x, then z.

### Up in the image

The coordinate axis of the data that points upwards when the rotation is 0. With y, x points right and z towards the camera. With z, x points right and y away from the camera. With x, y points right and z away from the camera.

### Projection

- **perspective**: distant parts look smaller, as with a real camera.
- **orthographic**: parallel lines stay parallel and sizes do not depend on the distance. Suited to technical figures.

### Field of view (°)

Perspective only. Opening angle along the longer side of the image. Small values (20 to 30) look like a telephoto lens, large values exaggerate depth. The automatic camera adjusts its distance.

### Visible width

Orthographic only. Length in data units that fits along the longer side of the image. Empty: chosen so that the scene fits.

### Fit

What the automatic camera brings into view:

- **isosurfaces + geometry**: everything that is visible.
- **isosurfaces**: only the isosurfaces. Large walls may run out of the image.
- **whole data box**: the complete sampled box. The view then stays the same when you change levels.

### Margin

Space around the scene for the automatic camera. 1 fits it exactly, 1.05 leaves 5 %.

### Position x, y, z

Position of the camera in data coordinates. Empty: automatic, the grey numbers show the current value. With a fixed position, *Fit* and *Margin* no longer move the camera, and a rotation moves it around the point it looks at.

### Look at x, y, z

The point in the centre of the image. Empty: the centre of the scene.

### Use the preview's view

Takes over direction, distance and projection currently shown in the preview as a fixed position.

### Standard view

Returns to the automatic position with the standard rotation. Projection, field of view, fit and margin are kept.

## Light {#light}

The preview does not show the light. Use *Quick render* to judge it.

### Rig

- **studio (key, fill, rim)**: three soft lights that are placed relative to the camera, for good contrast from any direction.
- **none**: only the light of the surroundings and lights defined in the config file under `lights`.

### Intensity

Brightness of the studio lights. 1 is the default, 0 switches them off.

### Sky gradient world

Light from the surroundings varies from ground to sky, which gives surfaces more depth and livelier reflections. Switched off, it comes evenly from all sides.

### World strength

Brightness of the light from the surroundings. Higher values soften the shadows.

### Background

Colour behind the scene. It does not influence the light. *Transparent background* on the *Render* page removes it.

## Isosurface meshes {#isosurface-meshes}

Fine-tuning of the surfaces in Blender. The smoothing and subdivision set here do not show in the preview.

### Field-gradient normals (smoother)

Computes the shading from the gradient of the field instead of from the triangles. Looks smoother without changing the shape. Not used for cylindrical data.

### Smoothing iterations

How often the surface is smoothed. 0 switches it off. Try 5 to 20 against visible steps. If the field itself is noisy, *Pre-smoothing* on the *Coordinates* page works better.

### Smoothing

- **laplacian**: largely keeps the volume of the surface.
- **smooth**: stronger, but shrinks thin structures slightly.

### Subdivision

Splits every triangle for rounder surfaces. Each step takes about four times the memory, so a higher sampling resolution is often the better choice.

# Render

## Blender {#blender}

*Quick render* uses at most 16 samples, half the resolution and at most 12 frames of these settings.

### Engine

- **Cycles (ray tracing)**: best quality, with correct glass, reflections and shadows.
- **EEVEE (fast)**: much faster, with simplified glass and shadows.
- **Workbench (draft)**: plain shading without real light, to check the layout only.

### Samples

Rays per pixel. More samples give less noise and take proportionally longer. With *Denoise*, 64 to 128 are usually enough; use 256 or more for glass and water.

### Resolution

Width and height of the image in pixels.

### Device

- **auto (GPU if available)**: uses a supported graphics card (NVIDIA, AMD, Intel or Apple), otherwise the processor.
- **GPU**: like *auto*, with a note in the log if no graphics card is found.
- **CPU**: always the processor. Slower, but not limited by the memory of the graphics card.

Only used by Cycles.

### Denoise

Removes the remaining noise after rendering. With very few samples fine details can look smeared. Only used by Cycles.

### Transparent background (PNG alpha)

The images get a transparent background for slides and posters. Videos cannot be transparent and show white instead.

### Colour

How brightness is converted to the colours of the image.

- **Standard**: colours as chosen, and a white background stays white.
- **AgX**: softer highlights and less saturated colours. Good for bright, glossy scenes.
- **Filmic**: the older variant of AgX.

### Exposure

Brightens or darkens the whole image, including the background. +1 doubles the brightness and −1 halves it.

### Blender

The Blender version that was found on this computer (hold the mouse over it to see the path). Another one can be selected with the environment variable `ISOBLEND_BLENDER`.

## Output {#output}

### Folder

Where the results are saved. Every render creates its own folder `<name>_<date>_<time>`, so nothing is overwritten. It holds the images and the `config.json` they were made with.

### Name

First part of the names of folder and video.

### Make a video (ffmpeg)

Combines the images into an `.mp4` next to the folder. Needs ffmpeg and more than one frame. The single images are kept.

### Save the Blender scene (.blend)

Saves the scene of the first frame as `scene.blend` to edit it in Blender by hand.
