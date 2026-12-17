@echo off
rem Opens the district layout editor. Keep this window open while editing; close it to stop.
cd /d "%~dp0"
".venv\Scripts\python.exe" layout_editor.py
