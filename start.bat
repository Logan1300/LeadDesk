@echo off
title LeadDesk
cd /d "%~dp0"

rem ---- find a working Python 3.10+ (the "py" launcher first, then "python") ----
set "PY="
py -3 -c "import sys; sys.exit(0 if sys.version_info>=(3,10) else 1)" >nul 2>nul && set "PY=py -3"
if not defined PY (
  python -c "import sys; sys.exit(0 if sys.version_info>=(3,10) else 1)" >nul 2>nul && set "PY=python"
)
if not exist ".venv\Scripts\python.exe" if not defined PY (
  echo.
  echo  Python 3.10 or newer was not found.
  echo  1. Install Python from https://www.python.org/downloads/
  echo  2. On the first installer screen tick "Add python.exe to PATH"
  echo  3. Double-click start.bat again
  echo.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo  First run: setting things up, this takes 2-3 minutes...
  %PY% -m venv .venv
  if errorlevel 1 ( echo Could not create the virtual environment. & pause & exit /b 1 )
  ".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
)

rem ---- install / update packages whenever requirements.txt changes (first run and after updates) ----
fc /b requirements.txt ".venv\req_installed.txt" >nul 2>nul
if errorlevel 1 (
  echo  Installing packages...
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 ( echo Installing packages failed - check your internet connection and try again. & pause & exit /b 1 )
  copy /y requirements.txt ".venv\req_installed.txt" >nul
)

rem ---- a "LeadDesk" shortcut with the app icon, in this folder (pin it to the taskbar or Start if you like) ----
if not exist "LeadDesk.lnk" powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%~dp0LeadDesk.lnk'); $s.TargetPath='%~dp0start.bat'; $s.WorkingDirectory='%~dp0'; $s.IconLocation='%~dp0static\icons\leaddesk.ico'; $s.Description='LeadDesk'; $s.Save()" >nul 2>nul

".venv\Scripts\python.exe" app.py
pause
