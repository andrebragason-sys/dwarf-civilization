@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" fortress_blog.py
start "" "Dwarf Civilization Blog.html"
