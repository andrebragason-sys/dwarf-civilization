@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" harness\fortress_ai.py --check
pause
