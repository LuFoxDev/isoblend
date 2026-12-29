# Installation

> **Warning:** isoblend has only been tested on Windows. Installing and using it on Linux and
> macOS is **not yet tested**.

## Install isoblend

### Windows installer

1. [Download isoblend](https://github.com/LuFoxDev/isoblend/archive/refs/heads/main.zip) and
   unzip it to a folder where it can stay.
2. Double-click `install.bat` and wait until it says *Done!* If Windows shows a warning, choose
   *More info* and *Run anyway*.

The installer sets up isoblend with its GUI, adds a desktop shortcut, and installs Python,
Blender and ffmpeg if they are missing. If you move the folder later, run `install.bat` again.

### Manual installation

**1. Install the requirements**

| Program | Needed for |
|---|---|
| [Python](https://www.python.org/downloads/) 3.11 or newer | isoblend itself |
| [Blender](https://www.blender.org/download/) 4.2 or newer (tested with 5.0) | rendering |
| [Git](https://git-scm.com/downloads) | the download |
| [ffmpeg](https://ffmpeg.org/download.html) (optional) | videos |

On Windows, you can install them with winget. Open a new terminal afterwards.

```powershell
winget install -e --id Python.Python.3.13
winget install -e --id BlenderFoundation.Blender
winget install -e --id Git.Git
winget install -e --id Gyan.FFmpeg
```

**2. Download isoblend**

```bash
git clone https://github.com/LuFoxDev/isoblend.git
cd isoblend
```

**3. Install it in a virtual environment**

Windows:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[gui,step]"
```

Linux / macOS (not yet tested):

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[gui,step]"
```

`gui` adds the graphical interface and `step` the import of STEP files. Both are optional.

**4. Check that isoblend finds Blender**

```bash
isoblend blender
```

## Run isoblend

**With the Windows installer:** double-click the **isoblend** shortcut on your desktop.

**With the manual installation:** open a terminal in the `isoblend` folder, activate the virtual
environment and start the GUI.

Windows:

```powershell
.venv\Scripts\Activate.ps1
isoblend gui
```

Linux / macOS (not yet tested):

```bash
source .venv/bin/activate
isoblend gui
```

The [first tutorial](tutorials/01-cylindrical-eigenmode.md) shows what to do next. To work
without the GUI, see [Command line and Python](COMMAND_LINE.md).

## Troubleshooting

| Problem | Solution |
|---|---|
| `install.bat` stops with an error | Read the message and run it again. If it still fails, use the manual installation. |
| *running scripts is disabled on this system* | Run `Set-ExecutionPolicy -Scope Process RemoteSigned` and activate the virtual environment again. This applies only to the current terminal. |
| `python` or `git` is not found | Open a new terminal. If that doesn't help, install the program again; for Python, tick *Add python.exe to PATH*. |
| `isoblend` is not found | Activate the virtual environment, see [Run isoblend](#run-isoblend). |
| *Blender not found* | Set `ISOBLEND_BLENDER` to the full path of the Blender program, see below. |
| You get images but no video | Install ffmpeg and open a new terminal. |

```powershell
$env:ISOBLEND_BLENDER = "D:\Programs\Blender\blender.exe"   # Windows
```

```bash
export ISOBLEND_BLENDER="/path/to/blender"                  # Linux / macOS
```
