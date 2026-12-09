@echo off
setlocal
set "DW_UI_LAUNCHER=%USERPROFILE%\AppData\Local\DocumentaWorks\bin\documenta-works.cmd"
if not exist "%DW_UI_LAUNCHER%" (
  echo Instale primeiro usando Instalar-Com-Tela.cmd.
  pause
  exit /b 1
)
call "%DW_UI_LAUNCHER%" setup-web
set "DW_UI_EXIT=%ERRORLEVEL%"
if not "%DW_UI_EXIT%"=="0" if not "%DW_UI_EXIT%"=="130" pause
exit /b %DW_UI_EXIT%
