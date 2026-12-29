@echo off
rem Installs isoblend on Windows: double-click this file.
rem Safe to run again, for example after moving the folder or updating.
setlocal DisableDelayedExpansion
title isoblend installer
cd /d "%~dp0"

if not exist "pyproject.toml" goto :not_unzipped

echo.
echo  isoblend installer
echo  ==================
echo.
echo  This will:
echo    1. install Python, Blender and ffmpeg, if they are missing
echo    2. install isoblend into this folder:
echo       "%CD%"
echo    3. put an isoblend shortcut on your desktop
echo.
echo  Windows may ask for permission on the way. Close this window to cancel.
echo.
pause

rem ---- Python ---------------------------------------------------------------
echo.
echo [1/5] Looking for Python 3.11 or newer ...
call :find_python
if defined PY goto :python_ok
echo       Not found. Installing Python 3.13 ...
call :winget_install Python.Python.3.13
call :find_python
if not defined PY goto :no_python
:python_ok
echo       OK

rem ---- isoblend -------------------------------------------------------------
echo.
echo [2/5] Installing isoblend. This can take several minutes ...
set "VPY=.venv\Scripts\python.exe"
if not exist "%VPY%" goto :make_venv
"%VPY%" -c "import pip" >nul 2>nul && goto :venv_ok
:make_venv
call %PY% -m venv --clear .venv
if errorlevel 1 goto :failed
:venv_ok
"%VPY%" -m pip install --disable-pip-version-check -e ".[gui,step]"
if errorlevel 1 goto :failed

rem ---- Blender --------------------------------------------------------------
echo.
echo [3/5] Looking for Blender ...
set "BLENDER_MISSING="
"%VPY%" -m isoblend.cli blender && goto :blender_ok
echo       Installing Blender ...
call :winget_install BlenderFoundation.Blender
"%VPY%" -m isoblend.cli blender || set "BLENDER_MISSING=1"
:blender_ok

rem ---- ffmpeg ---------------------------------------------------------------
echo.
echo [4/5] Looking for ffmpeg ...
set "FFMPEG_MISSING="
where ffmpeg >nul 2>nul && goto :ffmpeg_ok
echo       Not found. Installing ffmpeg ...
call :winget_install Gyan.FFmpeg
if errorlevel 1 set "FFMPEG_MISSING=1"
if defined FFMPEG_MISSING goto :ffmpeg_done
:ffmpeg_ok
echo       OK
:ffmpeg_done

rem ---- shortcut -------------------------------------------------------------
echo.
echo [5/5] Creating the desktop shortcut ...
set "SHORTCUT_MISSING="
set "ISOBLEND_ROOT=%CD%"
powershell -NoProfile -Command "$ErrorActionPreference = 'Stop'; $r = $env:ISOBLEND_ROOT; $s = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'isoblend.lnk')); $s.TargetPath = Join-Path $r '.venv\Scripts\isoblend-gui.exe'; $s.WorkingDirectory = $r; $s.IconLocation = Join-Path $r 'src\isoblend\gui\icon.ico'; $s.Save()"
if errorlevel 1 set "SHORTCUT_MISSING=1"
if not defined SHORTCUT_MISSING echo       OK

echo.
echo  ==================
if defined BLENDER_MISSING echo  isoblend is installed, but it cannot render yet: Blender is missing.
if defined BLENDER_MISSING echo  Install Blender from https://www.blender.org/download/
if not defined BLENDER_MISSING echo  Done! isoblend is installed.
if defined FFMPEG_MISSING echo  ffmpeg is missing: you get images, but no videos. See https://ffmpeg.org
if defined SHORTCUT_MISSING echo  No shortcut was created. Start .venv\Scripts\isoblend-gui.exe instead.
if not defined SHORTCUT_MISSING echo  Start it with the isoblend shortcut on your desktop.
echo.
echo  Keep this folder: isoblend runs from it. If you move it, run install.bat again.
echo.
pause
if defined BLENDER_MISSING exit /b 1
exit /b 0

rem ---- errors ---------------------------------------------------------------
:not_unzipped
echo.
echo  The other isoblend files are missing next to install.bat.
echo  If you opened a ZIP file: right-click it, choose "Extract All", and start
echo  install.bat from the extracted folder.
echo.
pause
exit /b 1

:no_python
echo.
echo  Python could not be installed automatically. Install it yourself from
echo  https://www.python.org/downloads/ and then start install.bat again.
echo.
pause
exit /b 1

:failed
echo.
echo  The installation did not finish. The reason is in the messages above.
echo  Check your internet connection, close isoblend if it is open, and start
echo  install.bat again.
echo.
pause
exit /b 1

rem ---- helpers --------------------------------------------------------------
rem Sets PY to the first 64-bit Python that is new enough. Just after winget has
rem installed Python it is not on this window's PATH, hence the full paths.
:find_python
set "PY="
call :try_python py -3.13
call :try_python python
call :try_python py -3
call :try_python "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
call :try_python "%ProgramFiles%\Python313\python.exe"
exit /b 0

:try_python
if defined PY exit /b 0
call %* -c "import sys; sys.exit(not (sys.version_info >= (3, 11) and sys.maxsize > 2**32))" >nul 2>nul && set PY=%*
exit /b 0

:winget_install
where winget >nul 2>nul || exit /b 1
call winget install -e --id %1 --source winget
exit /b
