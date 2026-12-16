Unicode True
!include "MUI2.nsh"
!include "LogicLib.nsh"

!ifndef OUT
  !define OUT "lemph-browser-setup-windows.exe"
!endif
!ifndef HELPER
  !define HELPER "lemph-download.exe"
!endif
!ifndef ICON
  !define ICON "lemph-browser.ico"
!endif

Name "Lemph Browser"
OutFile "${OUT}"
InstallDir "$PROGRAMFILES64\Lemph Browser"
InstallDirRegKey HKLM "Software\LemphBrowser" "InstallDir"
RequestExecutionLevel admin
BrandingText "Lemph Browser 1.4.1"
ShowInstDetails show
ShowUninstDetails show

!define MUI_ABORTWARNING
!define MUI_ICON "${ICON}"
!define MUI_UNICON "${ICON}"
!define MUI_WELCOMEPAGE_TITLE "Welcome to the Lemph Browser setup"
!define MUI_WELCOMEPAGE_TEXT "This setup installs Lemph Browser, the WebView2 loader, README, and icon into Program Files. You can choose another folder on the next page.$\r$\n$\r$\nThe default folder is C:\Program Files\Lemph Browser. Windows will ask for administrator approval. Settings and browsing data are stored in your user profile like other browsers.$\r$\n$\r$\nClick Next to continue."
!define MUI_DIRECTORYPAGE_TEXT_TOP "Choose the folder where Lemph Browser will be installed. The default is C:\Program Files\Lemph Browser."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\lemph-browser.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Run Lemph Browser now"
!define MUI_FINISHPAGE_TEXT "Lemph Browser was installed to:$\r$\n$INSTDIR$\r$\n$\r$\nDesktop and Start Menu shortcuts were created. Settings, history, and browsing data are stored in your user profile."
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Function DownloadComponent
  ; $R8 = source URL, $R9 = destination path
  StrCpy $R7 0
  ${Do}
    nsExec::ExecToStack '"$PLUGINSDIR\lemph-download.exe" "$R8" "$R9"'
    Pop $R6
    Pop $R5
    ${If} $R6 == "0"
      DetailPrint "Downloaded: $R9"
      ${ExitDo}
    ${EndIf}
    IntOp $R7 $R7 + 1
    ${If} $R7 >= 3
      MessageBox MB_ICONSTOP "Could not download:$\r$\n$R8$\r$\n$\r$\nCheck your internet connection and try again."
      Abort
    ${EndIf}
    Sleep 1000
  ${Loop}
FunctionEnd

Section "Install"
  SetShellVarContext all
  InitPluginsDir
  SetOutPath "$PLUGINSDIR"
  File "/oname=lemph-download.exe" "${HELPER}"
  SetOutPath "$INSTDIR"
  AddSize 2200

  StrCpy $R8 "https://lemph.stary.lol/downloads/components/windows/lemph-browser.exe"
  StrCpy $R9 "$INSTDIR\lemph-browser.exe"
  Call DownloadComponent

  StrCpy $R8 "https://lemph.stary.lol/downloads/components/windows/WebView2Loader.dll"
  StrCpy $R9 "$INSTDIR\WebView2Loader.dll"
  Call DownloadComponent

  StrCpy $R8 "https://lemph.stary.lol/downloads/components/windows/README-Windows.txt"
  StrCpy $R9 "$INSTDIR\README-Windows.txt"
  Call DownloadComponent

  StrCpy $R8 "https://lemph.stary.lol/downloads/components/windows/lemph-browser.ico"
  StrCpy $R9 "$INSTDIR\lemph-browser.ico"
  Call DownloadComponent

  ; Older setup versions installed a portable.txt marker; setup installs now use
  ; the standard per-user config and data folders.
  Delete "$INSTDIR\portable.txt"

  CreateDirectory "$SMPROGRAMS\Lemph Browser"
  CreateShortcut "$SMPROGRAMS\Lemph Browser\Lemph Browser.lnk" "$INSTDIR\lemph-browser.exe" "" "$INSTDIR\lemph-browser.ico" 0
  CreateShortcut "$SMPROGRAMS\Lemph Browser\Uninstall Lemph Browser.lnk" "$INSTDIR\uninstall.exe" "" "$INSTDIR\uninstall.exe" 0
  CreateShortcut "$DESKTOP\Lemph Browser.lnk" "$INSTDIR\lemph-browser.exe" "" "$INSTDIR\lemph-browser.ico" 0

  WriteUninstaller "$INSTDIR\uninstall.exe"
  WriteRegStr HKLM "Software\LemphBrowser" "InstallDir" "$INSTDIR"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\LemphBrowser" "DisplayName" "Lemph Browser"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\LemphBrowser" "DisplayVersion" "1.4.1"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\LemphBrowser" "Publisher" "Lemph"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\LemphBrowser" "InstallLocation" "$INSTDIR"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\LemphBrowser" "UninstallString" '"$INSTDIR\uninstall.exe"'
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\LemphBrowser" "DisplayIcon" "$INSTDIR\lemph-browser.ico"
  WriteRegDWORD HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\LemphBrowser" "EstimatedSize" 2200
  WriteRegDWORD HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\LemphBrowser" "NoModify" 1
  WriteRegDWORD HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\LemphBrowser" "NoRepair" 1
SectionEnd

Section "Uninstall"
  SetShellVarContext all
  Delete "$DESKTOP\Lemph Browser.lnk"
  Delete "$SMPROGRAMS\Lemph Browser\Lemph Browser.lnk"
  Delete "$SMPROGRAMS\Lemph Browser\Uninstall Lemph Browser.lnk"
  RMDir "$SMPROGRAMS\Lemph Browser"
  Delete "$INSTDIR\lemph-browser.exe"
  Delete "$INSTDIR\WebView2Loader.dll"
  Delete "$INSTDIR\README-Windows.txt"
  Delete "$INSTDIR\portable.txt"
  Delete "$INSTDIR\lemph-browser.ico"
  Delete "$INSTDIR\uninstall.exe"
  RMDir "$INSTDIR\config"
  RMDir "$INSTDIR\data"
  RMDir "$INSTDIR"
  DeleteRegKey HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\LemphBrowser"
  DeleteRegKey HKLM "Software\LemphBrowser"
SectionEnd
