@echo off
rem Start or continue a fort (0.100.84). Load a saved fort or embark a new one in Dwarf Fortress,
rem then run this. Before every start it asks the game which fort is loaded (harness\fortress_whichfort.py):
rem the same fort continues in its own folder; a new fort gets a new folder, and the storyteller
rem and the blog pick it up from there. Stop with "Stop Dwarf Civilization.cmd".
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
title Dwarf Civilization (kept running)
if exist autonomy-runtime\stop del autonomy-runtime\stop
rem 0.100.308: the job runner Claude uses on this computer is started here too (it closes itself when one is already
rem running), so a stop and a fresh start of the fort never leave it down (it went with the overseer on 2026-12-20).
start "Claude job runner" /min "%~dp0!Claude Job.cmd"
:again
if exist autonomy-runtime\stop goto done
".venv\Scripts\python.exe" -u harness\fortress_whichfort.py
if errorlevel 1 (
 echo %date% %time% Waiting for a fort; asking again in 30 seconds.
 timeout /t 30 /nobreak >nul
 goto again
)
set /p FORT=<autonomy-runtime\current-fort.txt
title Dwarf Civilization - %FORT% (kept running)
echo %date% %time% Starting the overseer for %FORT%.
".venv\Scripts\python.exe" -u harness\fortress_loop.py --autonomous --automation --state-dir forts\%FORT% %*
if exist autonomy-runtime\stop goto done
echo %date% %time% The overseer exited; restarting in 15 seconds.
timeout /t 15 /nobreak >nul
goto again
:done
echo Stopped on request.
