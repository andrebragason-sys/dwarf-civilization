@echo off
cd /d "%~dp0"
if not exist "autonomy-runtime" mkdir "autonomy-runtime"
echo stop>"autonomy-runtime\stop"
echo Stop requested. Play controls stop within a few seconds; any AI response may take longer to finish.
echo This stops the controller; it does not pause or close Dwarf Fortress.
pause
