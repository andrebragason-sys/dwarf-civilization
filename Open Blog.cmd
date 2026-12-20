@echo off
cd /d "%~dp0"
rem The site lives in site\ (clean-up phase 2, 2026-12-20): build the pages, copy in the forts' pages, open it.
".venv\Scripts\python.exe" fortress_blog.py
".venv\Scripts\python.exe" fortress_live.py --export >nul
start "" "site\Dwarf Civilization Blog.html"
