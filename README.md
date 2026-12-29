<h1 align="center">
  <img src="docs/assets/logo.png" alt="isoblend" width="420">
</h1>

<p align="center">
  Ray-traced isosurface images and videos of 2D and 3D fields, rendered with
  <a href="https://www.blender.org">Blender</a>. This tool was created specifically to work with results from the software <a href="https://gitlab.com/felics-group/FELiCS">FELiCS</a> but it also works with other data.
</p>

<p align="center">
  <a href="https://github.com/LuFoxDev/isoblend/actions/workflows/ci.yml"><img src="https://github.com/LuFoxDev/isoblend/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI status"></a>
  <a href="https://lufoxdev.github.io/isoblend/"><img src="https://img.shields.io/badge/docs-website-1f3fd6" alt="Documentation website"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0--or--later-blue" alt="License: GPL-3.0-or-later"></a>
  <a href="https://www.python.org"><img src="https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&amp;logoColor=white" alt="Python 3.11 or newer"></a>
  <a href="https://www.blender.org"><img src="https://img.shields.io/badge/blender-4.2%2B-E87D0D?logo=blender&amp;logoColor=white" alt="Blender 4.2 or newer"></a>
</p>

<p align="center">
  <b><a href="https://lufoxdev.github.io/isoblend/">Website</a></b> |
  <b><a href="docs/INSTALLATION.md">Installation</a></b> |
  <b><a href="docs/gallery/README.md">Gallery</a></b> |
  <b><a href="docs/TUTORIALS.md">Tutorials</a></b> |
  <b><a href="docs/USER_GUIDE.md">User Guide</a></b> |
  <b><a href="docs/COMMAND_LINE.md">Command line</a></b>
</p>

<table>
  <tr>
    <td align="center" width="60%"><img src="docs/assets/demo.gif" alt="Animated response mode of a turbulent flame"></td>
    <td align="center" width="40%"><a href="docs/tutorials/01-cylindrical-eigenmode.md"><img src="docs/assets/cylindrical_eigenmode.gif" alt="Animated eigenmode of a fuel injector"></a></td>
  </tr>
  <tr>
    <td valign="top">Response Mode of an Input-Output Analysis (ux component, azimuthal wavenumber m=0) of a turbulent flame (<a href="https://gitlab.com/felics-group/felics-tests/-/tree/development/cases/TURB_FLAME">FELiCS test-case</a>)</td>
    <td valign="top">Eigenmode (ur component, azimuthal wavenumber m=1) of a fuel injector geometry showing a precessing vortex core (<a href="https://gitlab.com/felics-group/felics-tests/-/tree/development/cases/PVC_FUEL_INJECTOR">FELiCS test-case</a>)</td>
  </tr>
</table>

More examples are in the [gallery](docs/gallery/README.md).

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
| Flow data | FELiCS modes (`.xmf`/`.h5`), `.vtu` |
| Geometry (optional) | gmsh `.msh`, STEP |

## Quick start

1. **Install isoblend.** On Windows,
   [download the ZIP file](https://github.com/LuFoxDev/isoblend/archive/refs/heads/main.zip),
   unzip it and double-click `install.bat`. For the manual installation, see
   [Installation](docs/INSTALLATION.md). Linux and macOS are **not yet tested**.
2. **Start the GUI** with the desktop shortcut, or with `isoblend gui` in a terminal.
3. **Open a data file**, go through the pages on the left, and click *Quick render* for a
   fast test or *Render* for the final result.

New to isoblend? The
[first tutorial](docs/tutorials/01-cylindrical-eigenmode.md) shows every step with
screenshots and includes the data.

## Documentation

| Guide | What is in it |
|---|---|
| [Installation](docs/INSTALLATION.md) | install and run isoblend, and help if something goes wrong |
| [Gallery](docs/gallery/README.md) | images and videos made with isoblend |
| [Tutorials](docs/TUTORIALS.md) | step-by-step guides with screenshots |
| [User Guide](docs/USER_GUIDE.md) | every setting, in the GUI and in the config file |
| [Command line and Python](docs/COMMAND_LINE.md) | commands, a first config, render output, how it works, Python API |

## Development

```bash
python -m pip install -e ".[gui,step,dev]"
ruff check src tests
pytest
```

To also run the integration tests, set `ISOBLEND_FELICS_TESTS` to a checkout of
the FELiCS test cases.

The help texts of the GUI are in
[src/isoblend/help/options.md](src/isoblend/help/options.md); after an edit, the GUI
shows the change at the next click. To work on the documentation website, see
[website/README.md](website/README.md).

## Acknowledgement

If you use isoblend to create an image or video, for example for a paper, a talk
or on a website, I kindly ask you to acknowledge this repository.

## AI statement

isoblend was developed with the help of AI: Claude Opus 5.5 and Claude Opus 5.6 from
Anthropic were used for the code and the documentation.

## License

Copyright (C) 2026 Lukas Maximilian Fuchs

isoblend is free software: you can redistribute it and/or modify it under the
terms of the GNU General Public License as published by the Free Software
Foundation, either version 3 of the License, or (at your option) any later
version (`GPL-3.0-or-later`). It comes without any warranty; see
[LICENSE](LICENSE) for details.

Images and videos you make with isoblend are not covered by this license. The
[acknowledgement](#acknowledgement) is a request, not a license condition.
