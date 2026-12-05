@echo off
cd /d "%~dp0"
echo Testing local Ollama with synthetic fortress observations. Game access is disabled.
".venv\Scripts\python.exe" fortress_model_rehearsal.py
set "rehearsal_exit=%errorlevel%"
pause
exit /b %rehearsal_exit%
