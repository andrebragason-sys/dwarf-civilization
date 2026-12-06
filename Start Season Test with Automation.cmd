@echo off
cd /d "%~dp0"
echo Load a DISPOSABLE copy of a fortress with accessible water before continuing.
echo This run also switches on DFHack standing orders, seedwatch, autofarm and autochop in that save.
pause
".venv\Scripts\python.exe" -u fortress_loop.py --autonomous --survival-only --automation --state-dir season-test-automation-progress
pause
