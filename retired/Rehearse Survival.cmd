@echo off
cd /d "%~dp0"
echo Running synthetic survival scenarios. No game or Ollama connection will be made.
".venv\Scripts\python.exe" -m unittest test_survival_scenarios -v
set "rehearsal_exit=%errorlevel%"
pause
exit /b %rehearsal_exit%
