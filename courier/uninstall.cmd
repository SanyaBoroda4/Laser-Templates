@echo off
rem Removes the file courier's scheduled task. Right-click this file and choose "Run as administrator".
rem It deletes nothing else: the folder can then be deleted by hand.
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0uninstall.ps1"
set RESULT=%ERRORLEVEL%
echo.
pause
exit /b %RESULT%
