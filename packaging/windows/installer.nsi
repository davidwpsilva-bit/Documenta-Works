Unicode true
!ifndef COMPANY_NAME
  !define COMPANY_NAME "Dati Tecnologia"
!endif
!ifndef FILE_VERSION
  !define FILE_VERSION "${VERSION}.0"
!endif

Name "Documenta Works"
Icon "../assets/documenta-works.ico"
UninstallIcon "../assets/documenta-works.ico"
OutFile "${OUTPUT}"
InstallDir "$LOCALAPPDATA\Programs\Documenta Works Desktop"
RequestExecutionLevel user
AutoCloseWindow true
SetCompressor /FINAL zlib
SetCompress off
SetDatablockOptimize off

VIProductVersion "${FILE_VERSION}"
VIFileVersion "${FILE_VERSION}"
VIAddVersionKey "ProductName" "Documenta Works"
VIAddVersionKey "CompanyName" "${COMPANY_NAME}"
VIAddVersionKey "FileDescription" "Instalador do Documenta Works Desktop"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "© ${COMPANY_NAME}"
VIAddVersionKey "OriginalFilename" "Documenta-Works-${VERSION}-Windows-x64.exe"

!ifdef SIGN_CMD
  !uninstfinalize '${SIGN_CMD} "%1"' = 0
  !finalize '${SIGN_CMD} "%1"' = 0
!endif

!include "x64.nsh"
!include "FileFunc.nsh"
!include "WordFunc.nsh"

!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\DocumentaWorksDesktop"
Var UpdateWork
Var InstallerMutex

Page instfiles
UninstPage uninstConfirm
UninstPage instfiles

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "Este instalador requer Windows x64."
    Abort
  ${EndIf}
  SetShellVarContext current
  System::Call 'kernel32::CreateMutexW(p 0, i 0, w "Local\DocumentaWorksDesktopInstaller") p .r0 ?e'
  Pop $1
  StrCpy $InstallerMutex $0
  ${If} $InstallerMutex == 0
  ${OrIf} $1 == 183
    SetErrorLevel 1
    MessageBox MB_ICONEXCLAMATION "Já existe um instalador do Documenta Works em execução." /SD IDOK
    Abort
  ${EndIf}
  ${If} ${FileExists} "$INSTDIR\Documenta Works.exe"
    ReadRegStr $0 HKCU "${UNINSTALL_KEY}" "DisplayVersion"
    ${If} $0 != ""
      ${VersionCompare} "$0" "${VERSION}" $1
      ${If} $1 == 1
        SetErrorLevel 1
        MessageBox MB_ICONINFORMATION "A versão $0 já instalada é mais recente que a deste instalador (${VERSION})." /SD IDOK
        Abort
      ${EndIf}
    ${EndIf}
  ${EndIf}
FunctionEnd

Function CloseInstalledApp
  ; Restrict termination strictly to processes running inside this installation folder
  ; (Documenta Works.exe and embedded resources\python\python.exe / MCP workers).
  System::Call 'kernel32::SetEnvironmentVariableW(w "DOCUMENTA_WORKS_INSTALL_DIR", w "$INSTDIR\") i .r0'
  ${If} $0 == 0
    SetErrors
    Return
  ${EndIf}
  nsExec::Exec /TIMEOUT=35000 '"$WINDIR\Sysnative\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -NonInteractive -Command "$$dir = $$env:DOCUMENTA_WORKS_INSTALL_DIR; function Get-AppProcs { Get-Process -ErrorAction SilentlyContinue | Where-Object { try { $$_.Path -and $$_.Path.StartsWith($$dir, [System.StringComparison]::OrdinalIgnoreCase) } catch { $$false } } }; @(Get-AppProcs) | Where-Object { $$_.MainWindowHandle -ne 0 } | ForEach-Object { [void]$$_.CloseMainWindow() }; for ($$n=0; $$n -lt 24; $$n++) { if (-not (Get-AppProcs)) { exit 0 }; Start-Sleep -Milliseconds 250 }; @(Get-AppProcs) | ForEach-Object { Stop-Process -Id $$_.Id -Force -ErrorAction SilentlyContinue }; for ($$n=0; $$n -lt 40; $$n++) { if (-not (Get-AppProcs)) { exit 0 }; Start-Sleep -Milliseconds 250 }; exit 1"'
  Pop $0
  System::Call 'kernel32::SetEnvironmentVariableW(w "DOCUMENTA_WORKS_INSTALL_DIR", p 0)'
  ClearErrors
  ${If} $0 != 0
    SetErrors
  ${EndIf}
FunctionEnd

Function .onInstSuccess
  IfSilent done
  SetOutPath "$INSTDIR"
  ClearErrors
  Exec '"$INSTDIR\Documenta Works.exe"'
  IfErrors 0 done
  MessageBox MB_ICONEXCLAMATION "Instalação concluída. Abra o Documenta Works pelo atalho na área de trabalho."
  done:
FunctionEnd

Section "Documenta Works"
  ${GetParent} "$INSTDIR" $0
  ClearErrors
  CreateDirectory "$0"
  IfErrors staging_failed
  GetTempFileName $UpdateWork "$0"
  IfErrors staging_failed
  Delete "$UpdateWork"
  CreateDirectory "$UpdateWork\app"
  IfErrors staging_failed
  InitPluginsDir
  SetOutPath "$PLUGINSDIR"
  File /oname=app.zip "${APP_ARCHIVE}"
  DetailPrint "Preparando a versão ${VERSION}..."
  nsExec::Exec '"$WINDIR\Sysnative\tar.exe" -xf "$PLUGINSDIR\app.zip" -C "$UpdateWork\app"'
  Pop $0
  StrCmp $0 0 0 staging_failed
  IfFileExists "$UpdateWork\app\Documenta Works.exe" 0 staging_failed
  IfFileExists "$UpdateWork\app\resources\python\python.exe" 0 staging_failed
  ClearErrors
  WriteUninstaller "$UpdateWork\app\Desinstalar.exe"
  IfErrors staging_failed

  IfFileExists "$INSTDIR\Documenta Works.exe" update_install
  IfFileExists "$INSTDIR\*.*" unknown_install
  Goto install_files

  update_install:
    DetailPrint "Fechando o Documenta Works para atualizar..."
    Call CloseInstalledApp
    IfErrors busy_close
    DetailPrint "Substituindo a instalação anterior..."
    StrCpy $1 0
  retry_rename:
    ClearErrors
    Rename "$INSTDIR" "$UpdateWork\previous"
    IfErrors 0 install_files
    IntOp $1 $1 + 1
    IntCmp $1 12 busy_rename 0 busy_rename
    Sleep 500
    Goto retry_rename

  install_files:
    ClearErrors
    Rename "$UpdateWork\app" "$INSTDIR"
    IfErrors restore_install
    SetDetailsPrint none
    RMDir /r "$UpdateWork"
    SetDetailsPrint both
    Goto register_install

  restore_install:
    IfFileExists "$UpdateWork\previous\Documenta Works.exe" 0 staging_failed
    ClearErrors
    Rename "$UpdateWork\previous" "$INSTDIR"
    IfErrors recovery_needed
    Goto busy_rename

  recovery_needed:
    SetErrorLevel 1
    Abort "A atualização foi interrompida. A instalação anterior está em $UpdateWork\previous."

  unknown_install:
    SetDetailsPrint none
    RMDir /r "$UpdateWork"
    SetDetailsPrint both
    SetErrorLevel 1
    Abort "A pasta de destino já existe e não tem uma instalação reconhecida do Documenta Works."

  busy_close:
    SetDetailsPrint none
    RMDir /r "$UpdateWork"
    SetDetailsPrint both
    SetErrorLevel 1
    Abort "Não foi possível fechar o Documenta Works (ou processos Python/MCP dele). Feche o aplicativo e terminais de IA e execute o instalador novamente."

  busy_rename:
    SetDetailsPrint none
    RMDir /r "$UpdateWork"
    SetDetailsPrint both
    SetErrorLevel 1
    Abort "A pasta do Documenta Works ainda está em uso por outro processo (ex.: antivírus, Explorer ou terminal aberto na pasta). Feche o que estiver usando a pasta e tente novamente."

  staging_failed:
  ${If} $UpdateWork != ""
    SetDetailsPrint none
    RMDir /r "$UpdateWork"
    SetDetailsPrint both
  ${EndIf}
  SetErrorLevel 1
  Abort "Não foi possível preparar a nova versão. Confira o espaço em disco e execute o instalador novamente."

  register_install:
  SetOutPath "$INSTDIR"
  CreateShortcut "$SMPROGRAMS\Documenta Works.lnk" "$INSTDIR\Documenta Works.exe" "" "$INSTDIR\resources\app\documenta-works.ico"
  CreateShortcut "$DESKTOP\Documenta Works.lnk" "$INSTDIR\Documenta Works.exe" "" "$INSTDIR\resources\app\documenta-works.ico"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "Documenta Works"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "Publisher" "${COMPANY_NAME}"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "UninstallString" '"$INSTDIR\Desinstalar.exe"'
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  Delete "$SMPROGRAMS\Documenta Works.lnk"
  Delete "$DESKTOP\Documenta Works.lnk"
  DeleteRegKey HKCU "${UNINSTALL_KEY}"
  RMDir /r "$LOCALAPPDATA\Programs\Documenta Works Desktop"
SectionEnd
