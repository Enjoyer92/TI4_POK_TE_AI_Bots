@echo off
title TI4 bots: save API key
echo The key is saved in your own Windows user settings, not in this folder.
echo.
set "KEY="
set /p "KEY=Paste your API key and press Enter: "
if not defined KEY goto empty
set "KEY=%KEY:"=%"
if not defined KEY goto empty
set "KEY=%KEY: =%"
if not defined KEY goto empty
setx ANTHROPIC_API_KEY "%KEY%" >nul
if errorlevel 1 goto failed
cls
echo Key saved. Close the bots window if it is open, then run start_bots.bat.
pause
exit /b 0
:empty
echo Nothing was pasted, so nothing changed.
pause
exit /b 1
:failed
echo Windows could not save the key.
pause
exit /b 1
