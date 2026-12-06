@echo off
cd /d "%~dp0"
echo Load a DISPOSABLE copy of a fortress with accessible water before continuing.
pause
".venv\Scripts\python.exe" -u fortress_loop.py --autonomous --survival-only --state-dir season-test-progress
pause
