@echo off
rem Chronicle only (owner, 2026-12-20): you play the fort; this only watches it and keeps its story and the site.
rem Nothing in the game is changed. Load your fort in Dwarf Fortress (with DFHack), then run this; leave it
rem running while you play. The first time, the setup wizard asks a few questions (run setup_wizard.py again
rem any time, for example between forts). Stop: close this window, or create autonomy-runtime\stop-chronicle.
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
title Dwarf Civilization - chronicle only
if not exist ".venv\Scripts\python.exe" (
 echo First time: making the Python environment...
 python -m venv .venv || (echo Python 3.11 or newer is needed: https://www.python.org/downloads/ & pause & exit /b)
 ".venv\Scripts\python.exe" -m pip install -q -r requirements.txt
)
if not exist chronicle-settings.json ".venv\Scripts\python.exe" setup_wizard.py
if exist autonomy-runtime\stop-chronicle del autonomy-runtime\stop-chronicle
:again
if exist autonomy-runtime\stop-chronicle goto done
".venv\Scripts\python.exe" -u fortress_whichfort.py
if errorlevel 1 (
 echo %date% %time% Waiting for a fort to be loaded; asking again in 30 seconds.
 timeout /t 30 /nobreak >nul
 goto again
)
set /p FORT=<autonomy-runtime\current-fort.txt
title Dwarf Civilization - chronicle of %FORT%
".venv\Scripts\python.exe" -u fortress_watch.py --state-dir %FORT%
if exist autonomy-runtime\stop-chronicle goto done
echo %date% %time% The watcher stopped; starting again in 15 seconds (a new fort is picked up by itself).
timeout /t 15 /nobreak >nul
goto again
:done
echo Stopped on request.
