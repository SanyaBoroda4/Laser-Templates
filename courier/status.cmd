@echo off
rem Says how the file courier is doing. It only reads.
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0status.ps1"
set RESULT=%ERRORLEVEL%
echo.
pause
exit /b %RESULT%
