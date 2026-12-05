@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" fortress_ai.py --allow-orders
pause
