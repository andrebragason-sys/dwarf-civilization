@echo off
cd /d "%~dp0"
echo started %date% %time% > "_claude\run.log"
call "_claude\job.cmd" >> "_claude\run.log" 2>&1
echo EXIT %errorlevel% %date% %time% >> "_claude\run.log"
