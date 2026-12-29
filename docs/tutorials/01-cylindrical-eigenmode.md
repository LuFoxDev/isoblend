# Tutorial 1: Animate an eigenmode in cylindrical coordinates

[← All tutorials](../TUTORIALS.md)

In this tutorial you turn a two-dimensional eigenmode into a three-dimensional
animation:

![The finished animation](../assets/cylindrical_eigenmode.gif)

The mode comes from a linear stability analysis (LSA) with
[FELiCS](https://gitlab.com/felics-group/FELiCS). It belongs to the swirling flow of a
fuel injector. FELiCS computed it in cylindrical coordinates, in the (x, r) plane only.
Around the axis it varies as e<sup>imθ</sup> with the azimuthal wavenumber **m = 1**,
which gives a single helix. isoblend uses this to build the full 3D field.

You need isoblend with its GUI, Blender, and ffmpeg for the video. See
[Installation](../INSTALLATION.md).

## Get the data

The data is one of the FELiCS test cases, `PVC_FUEL_INJECTOR`. You don't need to install
or run FELiCS, because the results are included.

1. **[Download the test case as a ZIP file](https://gitlab.com/felics-group/felics-tests/-/archive/development/felics-tests-development.zip?path=cases/PVC_FUEL_INJECTOR)**
   (about 10 MB).
2. Extract the ZIP file. On Windows, right-click it and choose *Extract All*.

All test cases are in the
[felics-tests repository](https://gitlab.com/felics-group/felics-tests/-/tree/development/cases)
(branch `development`).

These are the files that matter here:

```
cases/PVC_FUEL_INJECTOR/
├── OutModalCompare/
│   ├── Mode_Modal_Direct_Omega_1.276+0.148j.xmf   ← the mode: you open this file
│   ├── Mode_Modal_Direct_Omega_1.276+0.148j.h5    ← its values
│   └── mesh.h5                                    ← its grid
├── mesh/turbomeca_mesh_coarse.msh                 ← the walls
├── boundaries.json                                ← the names of the walls
└── pvc_fuel_injector.json                         ← the FELiCS settings, with m = 1
```

Keep the folder as it is: isoblend finds the other files from the location of the mode.

## 1. Start the GUI

Double-click the **isoblend** shortcut on your desktop. If you installed isoblend step by
step, switch the virtual environment on (see [Next time](../INSTALLATION.md#next-time)) and
run:

```bash
isoblend gui
```

## 2. Open the mode

Click **Open Data file (.xmf, .h5, .vtu)** and choose

```
cases/PVC_FUEL_INJECTOR/OutModalCompare/Mode_Modal_Direct_Omega_1.276+0.148j.xmf
```

![Start page with the button Open Data file](images/01/01-start-page.png)

You can also drop the file onto the window. The file name contains the complex angular
frequency of the mode, ω = 1.276 + 0.148i.

## 3. Get to know the window

After a moment, the mode appears in 3D:

![Main window with its areas](images/01/02-overview.png)

1. **Menu**: the settings pages. You go through them from top to bottom.
2. **Settings** of the chosen page. A **?** in the corner of a box explains all its options.
3. **Preview** of the scene. It follows your changes. Drag with the left mouse button to turn
   it, and use the mouse wheel to zoom.
4. **Time**: press ▶ or move the slider to see the oscillation.
5. **Render view**: turning the preview does not change the rendered image. *Show Render view*
   returns to what will be rendered, and *Use this view as Render view* renders from the view
   you see.
6. **Log**: what isoblend is doing. If something goes wrong, look here first.
7. **Status**: a short summary, or an error message in red.
8. **Quick render** for a fast test in low quality, and **Render** for the final result.

### Data

You can leave everything on this page as it is.

![Data page](images/01/03-data.png)

1. Open the page **Data**.
2. **Sources**: the loaded files. Here there is only one, called `main`.
3. **Selected source**: the file and what is in it. This one holds the velocities `ux`, `ur`
   and `ut` and the pressure `p`. The *(c)* means that they are complex, so they can be
   animated.
4. **Half-domain symmetry**: only for data that covers one half of the domain. Not needed here.
5. **?** opens the help for a box.

### Coordinates

The settings here are already correct, because isoblend found the FELiCS settings file of
the case.

![Coordinates page](images/01/04-coordinates.png)

1. Open the page **Coordinates**.
2. **Coordinate system**: *Cylindrical (x, r) × e^{imθ}*. The 2D data is continued around the
   x axis.
3. **Azimuthal expansion**: *Azimuthal m* is the azimuthal wavenumber, here 1. *Rendered
   sector* is the angle over which the isosurfaces are drawn; 360 is the full revolution.
4. **Sampling grid**: the grid on which the surfaces are computed. If they look faceted later,
   increase the *Resolution*. *Crop* limits the scene to a part of the data.

> If you open your own mode without a FELiCS settings file, set the coordinate system and m
> here yourself.

## 4. Choose the field and its levels

Open the page **Isosurfaces** (1). At first it shows the axial velocity `ux`. Open the list
**Field** (2) and choose `ur`, the radial velocity:

![Isosurfaces page with the field ux](images/01/05-field-ux.png)

The preview now shows `ur` (1). The surfaces are drawn at the default level of 0.2 (2):

![Isosurfaces page with the field ur](images/01/06-field-ur.png)

Now click into **Level(s)**, type `0.3` and press Enter. The surfaces become smaller, because
fewer points reach the higher level:

![Isosurfaces page with the level 0.3](images/01/07-level.png)

1. **Surfaces**: *± pair* draws two surfaces, one at the positive level (red) and one at the
   negative level (blue).
2. **Level(s)**: 0.3 puts them at +30 % and −30 % of the maximum. A lower level gives larger
   surfaces.
3. **Scale**: *relative to the maximum* makes the level a fraction of the maximum. With
   *absolute value* you enter it in the units of the field.
4. The maximum that is used. The amplitude of an eigenmode is arbitrary, so relative levels
   are usually the better choice.

## 5. Cut the walls open

Open the page **Geometry** (1):

![Geometry page with walls over 270 degrees](images/01/08-geometry.png)

- **Boundaries** (2) lists the boundaries of the simulation mesh. Under *Display* you choose
  how each one looks: *Solid*, *Solid + grid*, *Glass* or *Hidden*. Here the wall is solid, and
  the other boundaries are hidden.
- **Azimuthal expansion of the geometry** (3) sets how far the walls go around the axis. This
  is independent of the isosurfaces. At first the walls cover 270°, and a quarter is open.

Show only the rear half of the walls, so that nothing hides the mode:

![Geometry page with walls over 180 degrees](images/01/09-geometry-180.png)

1. Set **Rendered sector (°)** to `180`.
2. Set **Starting at θ (°)** to `180`. θ = 0 points up (+y) and θ = 90 points towards the
   viewer (+z), so the sector from 180 to 360 is the rear half. If you leave the start at 90,
   you get the lower half instead.
3. The scene has a new shape, so the camera of the render has moved, and a red warning *Not the
   Render view* appears. Click **Show Render view** to update the preview.

## 6. Set the animation and the render quality

Short and small is best for a first try. Open the page **Animation** (1):

![Animation page](images/01/10-animation.png)

- **Frames** (2): set it to `40`.
- **Periods** (3): leave it at 1. The 40 frames then show exactly one oscillation, and the
  video can be repeated without a jump.
- **Frames per second** (4): set it to `10`.

The length of the video is frames divided by frames per second: 40 / 10 = **4 seconds**. For
smoother motion, raise both by the same factor, for example 100 frames at 25 per second. This
also takes longer to render.

Then open the page **Render** (1):

![Render page](images/01/11-render-settings.png)

- **Samples** (2): set it to `64`. These are the light rays per pixel. Fewer samples are
  faster, but give more noise. *Denoise* removes most of it.
- **Resolution** (3): set it to `720` × `720` pixels. The preview adapts to the square image.
- **Output** (4): where the result is saved. By default, this is a folder `isoblend_renders`
  next to the data.

## 7. Render

Click **Render** at the top right (5 in the last picture). isoblend starts Blender in the
background and switches to the **Render** tab (1) as soon as the first image is ready:

![Window during the render](images/01/12-rendering.png)

The status (2) counts the frames, and the log (4) shows the messages from Blender. **Cancel**
(3) stops the render. How long it takes depends mostly on your graphics card.

When all frames are done, the status says *render finished* (1):

![Window after the render](images/01/13-finished.png)

Press ▶ (2) to play the animation. **Open result** (3) opens the video, and **Open folder**
shows the single images. The log (4) contains the path of the video.

Every render gets its own folder, named after the mode and the time, so nothing is
overwritten:

```
OutModalCompare/isoblend_renders/
├── Mode_Modal_Direct_Omega_1.276p0.148j_<date>_<time>.mp4    ← the video
└── Mode_Modal_Direct_Omega_1.276p0.148j_<date>_<time>/
    ├── config.json                                           ← all settings
    └── frame_0000.png … frame_0039.png                       ← the single images
```

To continue from these settings later, choose **Open previous isoblend run (.json)** on the
start page and open this `config.json`.

## What to try next

- For the final version, go back to 128 samples and 1920 × 1080 pixels.
- Show the walls as *Glass* on the **Geometry** page.
- Change the colours or the material under *Look* on the **Isosurfaces** page. The preview does
  not show materials, so check them with **Quick render**.

[← All tutorials](../TUTORIALS.md)
