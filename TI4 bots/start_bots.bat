@echo off
title TI4 bots
cd /d "%~dp0"
if not exist bot.py goto unpacked
set "PY=py"
py -c "import sys" >nul 2>nul
if not errorlevel 1 goto found
set "PY=python"
python -c "import sys" >nul 2>nul
if not errorlevel 1 goto found
echo Python was not found.
echo Install it from https://www.python.org/downloads/ and run install.bat.
pause
exit /b 1
:found
%PY% -c "import importlib.util, sys; sys.exit(importlib.util.find_spec('anthropic') is None)" >nul 2>nul
if errorlevel 1 goto package
%PY% bot.py
pause
exit /b
:package
echo The anthropic package is missing. Run install.bat first.
pause
exit /b 1
:unpacked
echo Unpack the whole zip into a folder first, then run this file from there.
pause
exit /b 1
