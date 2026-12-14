@echo off
rem Installs the file courier. Right-click this file and choose "Run as administrator".
rem   install.cmd         the real install
rem   install.cmd TEST    a rehearsal: its own task and folder, every upload marked as a test
setlocal
powershell.exe -NoProfile -Command "$p = [string](Get-ExecutionPolicy -Scope MachinePolicy); $u = [string](Get-ExecutionPolicy -Scope UserPolicy); if (@('Restricted','AllSigned') -contains $p -or @('Restricted','AllSigned') -contains $u) { exit 3 }"
if errorlevel 3 (
  echo This PC forbids PowerShell scripts by policy. The courier cannot be installed here.
  echo Nothing was changed. Tell the person who set this PC up.
  echo.
  pause
  exit /b 3
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" %*
set RESULT=%ERRORLEVEL%
echo.
pause
exit /b %RESULT%
