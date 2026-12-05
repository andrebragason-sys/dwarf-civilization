@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" fortress_loop.py --review
pause
