@echo off
title Dwarf Civilization
cd /d "%~dp0"
".venv\Scripts\python.exe" -u fortress_loop.py --autonomous
pause
