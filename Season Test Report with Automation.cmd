@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" fortress_season_report.py --state-dir season-test-automation-progress
pause
