@echo off
setlocal
where pythonw >nul 2>nul
if errorlevel 1 (
  python "%~dp0installer_gui.pyw"
  exit /b 1
)
start "" pythonw "%~dp0installer_gui.pyw"
exit /b 0
