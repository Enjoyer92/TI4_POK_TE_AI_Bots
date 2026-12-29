@echo off
title TI4 bots: install
cd /d "%~dp0"
if not exist requirements.txt goto unpacked
set "PY=py"
py -c "import sys" >nul 2>nul
if not errorlevel 1 goto found
set "PY=python"
python -c "import sys" >nul 2>nul
if not errorlevel 1 goto found
echo Python was not found.
echo Install it from https://www.python.org/downloads/ and run this file again.
pause
exit /b 1
:found
%PY% -m pip install --upgrade -r requirements.txt
if errorlevel 1 goto failed
echo.
echo Done. Next, run set_key.bat to save your API key.
pause
exit /b 0
:failed
echo.
echo The installation failed. The lines above say why.
pause
exit /b 1
:unpacked
echo Unpack the whole zip into a folder first, then run this file from there.
pause
exit /b 1
