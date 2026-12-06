@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
title Dwarf Civilization (kept running)
if exist autonomy-runtime\stop del autonomy-runtime\stop
:again
echo %date% %time% Starting the overseer.
".venv\Scripts\python.exe" -u fortress_loop.py --autonomous --automation --state-dir play-progress %*
if exist autonomy-runtime\stop goto done
echo %date% %time% The overseer exited; restarting in 15 seconds.
timeout /t 15 /nobreak >nul
goto again
:done
echo Stopped on request.
