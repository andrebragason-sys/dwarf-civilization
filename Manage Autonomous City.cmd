@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" fortress_loop.py --manage --goal-file city_goal_autonomous.json --state-dir city-autonomy-progress
pause
