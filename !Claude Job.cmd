@echo off
cd /d "%~dp0"
title Claude job runner - close this window to stop
echo Claude job runner: waiting for jobs. Close this window to stop.
:loop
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
