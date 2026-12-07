@echo off
cd /d "%~dp0"
title Claude job runner - close this window to stop
rem Claude's job runner (0.78.0). Control: write "stop" to _claude\runner-control and it
rem closes; write "run" and the overseer starts it again within a minute or so when it is
rem not answering (fortress_runner.py). One runner at a time: if another wrote its
rem heartbeat (_claude\runner.alive) in the last ten seconds, this one closes.
if not exist "_claude" mkdir "_claude"
if exist "_claude\runner.alive" (
 ".venv\Scripts\python.exe" -c "import os,sys,time; sys.exit(0 if time.time()-os.path.getmtime(r'_claude\runner.alive')<10 else 1)" && (
  echo Another job runner is already running; this one closes.
  timeout /t 5 /nobreak >nul
  exit /b
 )
)
echo Claude job runner: waiting for jobs. Close this window, or write "stop" to _claude\runner-control, to stop.
:loop
echo %date% %time%> "_claude\runner.alive"
set "CTL="
if exist "_claude\runner-control" set /p CTL=<"_claude\runner-control"
if /i "%CTL%"=="stop" (
 echo Stopped on request.
 exit /b
)
if exist "_claude\go" (
 set /p NAME=<"_claude\go"
 del "_claude\go"
 call :run
)
timeout /t 2 /nobreak >nul
goto loop
:run
echo started %date% %time% > "_claude\%NAME%.log"
call "_claude\job.cmd" >> "_claude\%NAME%.log" 2>&1
echo EXIT %errorlevel% %date% %time% >> "_claude\%NAME%.log"
exit /b
