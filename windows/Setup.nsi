Unicode true
RequestExecutionLevel user
ManifestDPIAware true
!include "MUI2.nsh"
!include "x64.nsh"
!include "Sections.nsh"

!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\Blunderware"
!define VERSION "1.0.8"
Var WelcomeTitle
Var WelcomeText
Name "Blunderware"
OutFile "${OUTPUT}"
InstallDir "$LOCALAPPDATA\Programs\Blunderware"
SetCompressor zlib
BrandingText "Blunderware ${VERSION}"
VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "Blunderware"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "FileVersion" "${VERSION}.0"
VIAddVersionKey "FileDescription" "Blunderware Setup"
VIAddVersionKey "OriginalFilename" "Blunderware-Setup.exe"
VIAddVersionKey "LegalCopyright" "Third-party notices included with the application"

!define MUI_ICON "Blunderware.ico"
!define MUI_UNICON "Blunderware.ico"
!define MUI_WELCOMEFINISHPAGE_BITMAP "Wizard.bmp"
!define MUI_UNWELCOMEFINISHPAGE_BITMAP "Wizard.bmp"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "$WelcomeTitle"
!define MUI_WELCOMEPAGE_TEXT "$WelcomeText"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\Blunderware.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Open Blunderware"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH
!insertmacro MUI_LANGUAGE "English"

; Check existing binaries without writing to them. Do this before extracting
; anything so a locked file cannot leave a mixed-version installation.
Function CheckInUse
  IfFileExists "$0" 0 done
  retry:
    System::Call 'kernel32::CreateFileW(w r0, i 0x40000000, i 0, p 0, i 3, i 0, p 0) p.r1'
    ${If} $1 == -1
      MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "Setup cannot replace $0.$\r$\n$\r$\nExit Blunderware using Quit Blunderware in the system tray, then click Retry." /SD IDCANCEL IDRETRY retry
      SetErrorLevel 2
      Abort
    ${EndIf}
    System::Call 'kernel32::CloseHandle(p r1)'
  done:
FunctionEnd

Section "Blunderware and Stockfish 19" Main
  SectionIn RO
  SetShellVarContext current
  StrCpy $0 "$INSTDIR\Blunderware.exe"
  Call CheckInUse
  StrCpy $0 "$INSTDIR\engines\stockfish\stockfish-windows-x86-64-universal.exe"
  Call CheckInUse
  StrCpy $0 "$INSTDIR\Uninstall.exe"
  Call CheckInUse
  SetOverwrite on
  SetOutPath "$INSTDIR"
  File /r "${PAYLOAD}\*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$SMPROGRAMS\Blunderware.lnk" "$INSTDIR\Blunderware.exe"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "Blunderware"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayIcon" "$INSTDIR\Blunderware.exe"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoRepair" 1
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "EstimatedSize" ${SIZE_KB}
SectionEnd

Section /o "Desktop shortcut" DesktopLink
  CreateShortcut "$DESKTOP\Blunderware.lnk" "$INSTDIR\Blunderware.exe"
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "DesktopShortcut" 1
SectionEnd

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_OK|MB_ICONSTOP "Blunderware requires 64-bit Windows." /SD IDOK
    Abort
  ${EndIf}
  SetShellVarContext current
  ReadRegStr $0 HKCU "${UNINSTALL_KEY}" "InstallLocation"
  ${If} $0 == "$INSTDIR"
  ${OrIf} ${FileExists} "$INSTDIR\Blunderware.exe"
  ${OrIf} ${FileExists} "$INSTDIR\Uninstall.exe"
    StrCpy $WelcomeTitle "Reinstall Blunderware"
    StrCpy $WelcomeText "Blunderware is already installed. Setup will update or repair it in place with version ${VERSION}.$\r$\n$\r$\nYour settings and custom engine selection will be kept. You do not need to uninstall or delete anything.$\r$\n$\r$\nQuit Blunderware before continuing."
    SectionSetText ${Main} "Reinstall Blunderware and Stockfish 19"
    ReadRegDWORD $1 HKCU "${UNINSTALL_KEY}" "DesktopShortcut"
    ${If} $1 == 1
      !insertmacro SelectSection ${DesktopLink}
    ${EndIf}
  ${Else}
    StrCpy $WelcomeTitle "Welcome to Blunderware Setup"
    StrCpy $WelcomeText "Install Blunderware and Stockfish 19 for your Windows account.$\r$\n$\r$\nUse engine assistance only where permitted, such as bot practice or reviewing finished games."
  ${EndIf}
FunctionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${Main} "Install the app, its engine and a Start menu shortcut. No separate Python or Stockfish installation is needed."
  !insertmacro MUI_DESCRIPTION_TEXT ${DesktopLink} "Add a Blunderware shortcut to your desktop."
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Section "Uninstall"
  SetShellVarContext current
  ReadRegStr $0 HKCU "${UNINSTALL_KEY}" "InstallLocation"
  StrCmp $0 "$INSTDIR" +3
    MessageBox MB_OK|MB_ICONSTOP "Run the uninstaller from the installed Blunderware folder." /SD IDOK
    Abort
  ReadRegDWORD $1 HKCU "${UNINSTALL_KEY}" "DesktopShortcut"
  StrCmp $1 "1" 0 +2
    Delete "$DESKTOP\Blunderware.lnk"
  Delete "$SMPROGRAMS\Blunderware.lnk"
  !include "${MANIFEST}"
  DeleteRegKey HKCU "${UNINSTALL_KEY}"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
