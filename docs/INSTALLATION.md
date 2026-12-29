# Installation

You only do this once. On Windows, choose one of two ways:

- **[Option 1: Double-click `install.bat`](#option-1-double-click-installbat-windows).**
  The easy way: it does everything for you.
- **[Option 2: Step by step](#option-2-step-by-step-windows-linux-macos).**
  You type the commands yourself.

On Linux and macOS, use option 2.

## Option 1: Double-click install.bat (Windows)

1. [Download isoblend as a ZIP file](https://github.com/LuFoxDev/isoblend/archive/refs/heads/main.zip).
2. Right-click the ZIP file, choose *Extract All*, and pick a folder where
   isoblend can stay, for example your home folder. isoblend runs from there.
3. Open the extracted folder and double-click `install.bat`. Windows may hide the
   ending and show only `install`.
4. Press a key to start, and wait until it says *Done!* This can take several
   minutes. If it asks you something, for example to accept the terms of the
   download service, read it and answer in the window.
5. Double-click the new **isoblend** shortcut on your desktop.

It installs Python, Blender and ffmpeg if they are missing, and then isoblend
itself with the graphical interface and the STEP import.

If Windows shows *Windows protected your PC*, that's because the file was
downloaded from the internet. Click *More info*, then *Run anyway*, if you trust
this repository.

If you move the folder later, double-click `install.bat` again.

That's all. Go on with the [first tutorial](tutorials/01-cylindrical-eigenmode.md).

## Option 2: Step by step (Windows, Linux, macOS)

You type the commands into a terminal: copy one block at a time, paste it, press
Enter, and wait until it has finished.

### Step 1: Install the programs isoblend needs

| Program | What it is for |
|---|---|
| [Python](https://www.python.org/downloads/) 3.11 or newer | runs isoblend |
| [Blender](https://www.blender.org/download/) 4.2 or newer (tested with 5.0) | renders the images; you never have to open it yourself |
| [Git](https://git-scm.com/downloads) | downloads isoblend |
| [ffmpeg](https://ffmpeg.org/download.html) (optional) | turns the images into a video |

**Windows:** open the Start menu, type `PowerShell` and press Enter. Then run
these lines, leaving out any program you already have:

```powershell
winget install -e --id Python.Python.3.13
winget install -e --id BlenderFoundation.Blender
winget install -e --id Git.Git
winget install -e --id Gyan.FFmpeg
```

**Linux / macOS:** install the programs from the links above or with your package
manager.

**Then close the terminal and open a new one.** Otherwise it doesn't find the
new programs.

### Step 2: Download isoblend

This creates a folder called `isoblend` in your home folder and goes into it:

```bash
cd ~
git clone https://github.com/LuFoxDev/isoblend.git
cd isoblend
```

### Step 3: Install isoblend

The first command creates a *virtual environment*: a private folder (`.venv`)
for isoblend's Python packages, so they can't disturb other programs. The second
one switches it on. The third one installs isoblend and can take a few minutes.

**Windows**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[gui,step]"
```

**Linux / macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[gui,step]"
```

After the second command, your prompt starts with `(.venv)`. If it doesn't, see
[Something went wrong?](#something-went-wrong) before you go on.

`gui` adds the graphical interface and `step` the import of STEP (CAD) files.
Leave out what you don't need.

### Step 4: Check that it works

```bash
isoblend blender
```

You should see a line like this:

```
using    : C:\Program Files\Blender Foundation\Blender 5.0\blender.exe  (Blender 5.0.0)
```

Done! Start isoblend with:

```bash
isoblend gui
```

Then go on with the [first tutorial](tutorials/01-cylindrical-eigenmode.md).

## Next time

You don't have to install anything again. If you used `install.bat`, double-click
the desktop shortcut. Otherwise, open a terminal, switch the virtual
environment on, and start isoblend:

**Windows**

```powershell
cd ~\isoblend
.venv\Scripts\Activate.ps1
isoblend gui
```

**Linux / macOS**

```bash
cd ~/isoblend
source .venv/bin/activate
isoblend gui
```

## Something went wrong?

| Problem | Solution |
|---|---|
| `install.bat` stops with an error | Read the message in the window, then double-click `install.bat` again; that is safe. If it still fails, use option 2. |
| Windows: *running scripts is disabled on this system* | Run `Set-ExecutionPolicy -Scope Process RemoteSigned`, then `.venv\Scripts\Activate.ps1` again. This only applies to the current window, so repeat it in each new one. |
| `python` or `git` is not found | Close the terminal and open a new one. If that doesn't help, install the program again (step 1). For Python, tick *Add python.exe to PATH* if the installer shows it. |
| `isoblend` is not found | The virtual environment is off. Run the commands from [Next time](#next-time). |
| *Blender not found* | Tell isoblend where Blender is, see below. |
| You get images but no video | ffmpeg is missing. Install it (step 1) and open a new terminal. |

If Blender is in an unusual place, set `ISOBLEND_BLENDER` to the full path of the
Blender program, in the same terminal in which you then start isoblend:

```powershell
$env:ISOBLEND_BLENDER = "D:\Programs\Blender\blender.exe"   # Windows
```

```bash
export ISOBLEND_BLENDER="/path/to/blender"                  # Linux / macOS
```
