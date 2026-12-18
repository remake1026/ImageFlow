Unicode true
!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "FileFunc.nsh"
!include "x64.nsh"
!include "WinVer.nsh"
!include "nsDialogs.nsh"
!include "Sections.nsh"
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\ImageFlow"
Name "ImageFlow"
OutFile "${OUTPUT}"
InstallDir "$LOCALAPPDATA\Programs\ImageFlow"
InstallDirRegKey HKCU "${KEY}" "InstallLocation"
RequestExecutionLevel user
ManifestSupportedOS Win10
ManifestDPIAware true
SetCompressor /SOLID lzma
SetCompressorDictSize 32
BrandingText "ImageFlow ${VERSION} | Windows 32 / 64 位自动匹配"
VIProductVersion "${VERSION}.0"
VIAddVersionKey /LANG=2052 "ProductName" "ImageFlow 安装程序"
VIAddVersionKey /LANG=2052 "FileDescription" "ImageFlow 安装向导"
VIAddVersionKey /LANG=2052 "FileVersion" "${VERSION}"
VIAddVersionKey /LANG=2052 "LegalCopyright" "ImageFlow contributors"
!define MUI_ICON "..\resources\imageflow-logo.ico"
!define MUI_UNICON "..\resources\imageflow-logo.ico"
!define MUI_ABORTWARNING
PageEx custom
  PageCallbacks OptionsCreate OptionsLeave
  Caption " - 安装选项"
PageExEnd
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\ImageFlow.exe"
!define MUI_FINISHPAGE_RUN_TEXT "运行 ImageFlow"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH
!insertmacro MUI_LANGUAGE "SimpChinese"
Var DirectoryControl
Var BrowseControl
Var DesktopChoice
Var MenuChoice
Var DesktopControl
Var MenuControl
Var MutexHandle
Var Architecture

Function .onInit
  SetShellVarContext current
  ${If} ${RunningX64}
    SetRegView 64
  ${Else}
    SetRegView 32
  ${EndIf}
  ; Read the matching registry view; an explicit /D always takes precedence.
  ${GetParameters} $0
  ClearErrors
  ${GetOptions} $0 "/D=" $1
  ${If} ${Errors}
    ReadRegStr $1 HKCU "${KEY}" "InstallLocation"
    ${If} $1 != ""
      StrCpy $INSTDIR $1
    ${EndIf}
  ${EndIf}
  ${IfNot} ${AtLeastWin10}
    MessageBox MB_OK|MB_ICONSTOP "ImageFlow 需要 Windows 10 1809 或更高版本。" /SD IDOK
    SetErrorLevel 1
    Quit
  ${EndIf}
  ReadRegStr $0 HKLM "SOFTWARE\Microsoft\Windows NT\CurrentVersion" "CurrentBuildNumber"
  ${If} $0 < 17763
    MessageBox MB_OK|MB_ICONSTOP "请先将 Windows 更新至 Windows 10 1809 或更高版本。" /SD IDOK
    SetErrorLevel 1
    Quit
  ${EndIf}
  ; Windows 10 ARM64 can emulate x86; Windows 11 adds x64 emulation.
  StrCpy $Architecture "x86"
  ${If} ${IsNativeAMD64}
    StrCpy $Architecture "x64"
  ${ElseIf} ${IsNativeARM64}
    ${If} $0 >= 22000
      StrCpy $Architecture "x64"
    ${EndIf}
  ${ElseIfNot} ${IsNativeIA32}
    MessageBox MB_OK|MB_ICONSTOP "此系统架构不受支持。" /SD IDOK
    SetErrorLevel 1
    Quit
  ${EndIf}
  ${If} $Architecture == "x64"
    SectionSetSize 0 ${SIZE_X64_KB}
  ${Else}
    SectionSetSize 0 ${SIZE_X86_KB}
  ${EndIf}
  System::Call 'kernel32::CreateMutexW(p 0, i 0, w "Local\ImageFlowSetup") p .r0 ?e'
  StrCpy $MutexHandle $0
  Pop $1
  ${If} $1 = 183
    MessageBox MB_OK|MB_ICONSTOP "已有 ImageFlow 安装程序正在运行。" /SD IDOK
    SetErrorLevel 1
    Quit
  ${EndIf}
  StrCpy $DesktopChoice ${BST_CHECKED}
  StrCpy $MenuChoice ${BST_CHECKED}
  ClearErrors
  ReadRegDWORD $0 HKCU "${KEY}" "DesktopShortcut"
  ${IfNot} ${Errors}
    StrCpy $DesktopChoice $0
  ${EndIf}
  ClearErrors
  ReadRegDWORD $0 HKCU "${KEY}" "StartMenuShortcut"
  ${IfNot} ${Errors}
    StrCpy $MenuChoice $0
  ${EndIf}
  ${GetParameters} $0
  ClearErrors
  ${GetOptions} $0 "/DESKTOP=" $1
  ${IfNot} ${Errors}
    StrCpy $DesktopChoice $1
  ${EndIf}
  ClearErrors
  ${GetOptions} $0 "/STARTMENU=" $1
  ${IfNot} ${Errors}
    StrCpy $MenuChoice $1
  ${EndIf}
FunctionEnd

Function OptionsCreate
  !insertmacro MUI_HEADER_TEXT "安装 ImageFlow ${VERSION}" "已自动匹配 $Architecture 版本，无需联网或另装运行库。"
  nsDialogs::Create 1018
  Pop $0
  ${If} $0 == error
    Abort
  ${EndIf}
  GetDlgItem $0 $HWNDPARENT 1
  SendMessage $0 ${WM_SETTEXT} 0 "STR:一键安装"
  ${NSD_CreateLabel} 0u 3u 100% 12u "安装位置"
  Pop $0
  ${NSD_CreateDirRequest} 0u 19u 225u 14u "$INSTDIR"
  Pop $DirectoryControl
  ${NSD_CreateBrowseButton} 230u 18u 65u 16u "浏览…"
  Pop $BrowseControl
  ${NSD_OnClick} $BrowseControl BrowseDirectory
  ${NSD_CreateCheckbox} 0u 47u 100% 16u "创建桌面快捷方式"
  Pop $DesktopControl
  ${NSD_SetState} $DesktopControl $DesktopChoice
  ${NSD_CreateCheckbox} 0u 70u 100% 16u "创建开始菜单快捷方式"
  Pop $MenuControl
  ${NSD_SetState} $MenuControl $MenuChoice
  ${NSD_CreateLabel} 0u 99u 100% 36u "支持 Windows 10 1809 及以上版本，更新前请先关闭 ImageFlow。$\r$\n安装完成后，也可以直接运行安装目录中的 ImageFlow.exe。"
  Pop $0
  nsDialogs::Show
FunctionEnd

Function BrowseDirectory
  Pop $0
  ${NSD_GetText} $DirectoryControl $0
  nsDialogs::SelectFolderDialog "选择 ImageFlow 安装目录" "$0"
  Pop $0
  ${If} $0 != error
    ${NSD_SetText} $DirectoryControl "$0"
  ${EndIf}
FunctionEnd

Function OptionsLeave
  ${NSD_GetText} $DirectoryControl $0
  ${If} $0 == ""
    MessageBox MB_OK|MB_ICONSTOP "请选择安装目录。"
    Abort
  ${EndIf}
  GetFullPathName $INSTDIR "$0"
  Call CheckDirectory
  ${NSD_GetState} $DesktopControl $DesktopChoice
  ${NSD_GetState} $MenuControl $MenuChoice
FunctionEnd

; Accept only an empty folder or an existing ImageFlow installation.
Function CheckDirectory
  ${GetRoot} "$INSTDIR" $0
  ${If} $INSTDIR == $0
  ${OrIf} $INSTDIR == "$0\"
    Goto bad_directory
  ${EndIf}
  IfFileExists "$INSTDIR\ImageFlow.exe" directory_ok
  FindFirst $0 $1 "$INSTDIR\*"
  directory_loop:
    StrCmp $1 "" directory_empty
    StrCmp $1 "." directory_next
    StrCmp $1 ".." directory_next
    FindClose $0
    Goto bad_directory
  directory_next:
    FindNext $0 $1
    Goto directory_loop
  directory_empty:
    FindClose $0
  directory_ok:
    Return
  bad_directory:
    MessageBox MB_OK|MB_ICONSTOP "请选择空文件夹或已有 ImageFlow 的安装文件夹，不要选择磁盘根目录或其他软件的目录。" /SD IDOK
    SetErrorLevel 2
    Abort
FunctionEnd

!macro CheckNotRunning PREFIX
  IfFileExists "$INSTDIR\ImageFlow.exe" 0 ${PREFIX}not_running
  ClearErrors
  FileOpen $0 "$INSTDIR\ImageFlow.exe" a
  IfErrors 0 ${PREFIX}close_probe
  MessageBox MB_OK|MB_ICONSTOP "请先关闭此安装目录中正在运行的 ImageFlow，再重试。" /SD IDOK
  SetErrorLevel 3
  Abort
  ${PREFIX}close_probe:
    FileClose $0
  ${PREFIX}not_running:
!macroend

Section "ImageFlow"
  Call CheckDirectory
  !insertmacro CheckNotRunning "install_"
  SetOutPath "$INSTDIR"
  SetOverwrite on
  ClearErrors
  ${If} $Architecture == "x64"
    File /r "${PAYLOAD_X64}\*.*"
  ${Else}
    File /r "${PAYLOAD_X86}\*.*"
  ${EndIf}
  ${If} ${Errors}
    MessageBox MB_OK|MB_ICONSTOP "文件写入失败，请检查安装目录权限和可用磁盘空间后重试。" /SD IDOK
    SetErrorLevel 4
    Abort
  ${EndIf}
  SetOutPath "$INSTDIR"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "${KEY}" "DisplayName" "ImageFlow"
  WriteRegStr HKCU "${KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${KEY}" "Architecture" "$Architecture"
  WriteRegStr HKCU "${KEY}" "Publisher" "ImageFlow"
  WriteRegStr HKCU "${KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\ImageFlow.exe,0"
  WriteRegStr HKCU "${KEY}" "UninstallString" '$\"$INSTDIR\Uninstall.exe$\"'
  WriteRegStr HKCU "${KEY}" "QuietUninstallString" '$\"$INSTDIR\Uninstall.exe$\" /S'
  WriteRegStr HKCU "${KEY}" "URLInfoAbout" "https://github.com/remake1026/ImageFlow"
  WriteRegDWORD HKCU "${KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${KEY}" "NoRepair" 1
  ${If} $Architecture == "x64"
    WriteRegDWORD HKCU "${KEY}" "EstimatedSize" ${SIZE_X64_KB}
  ${Else}
    WriteRegDWORD HKCU "${KEY}" "EstimatedSize" ${SIZE_X86_KB}
  ${EndIf}
  ${If} $DesktopChoice == ${BST_CHECKED}
    CreateShortCut "$DESKTOP\ImageFlow.lnk" "$INSTDIR\ImageFlow.exe" "" "$INSTDIR\ImageFlow.exe" 0
  ${Else}
    ReadRegDWORD $0 HKCU "${KEY}" "DesktopShortcut"
    ${If} $0 == 1
      Delete "$DESKTOP\ImageFlow.lnk"
    ${EndIf}
  ${EndIf}
  ${If} $MenuChoice == ${BST_CHECKED}
    CreateDirectory "$SMPROGRAMS\ImageFlow"
    CreateShortCut "$SMPROGRAMS\ImageFlow\ImageFlow.lnk" "$INSTDIR\ImageFlow.exe" "" "$INSTDIR\ImageFlow.exe" 0
    CreateShortCut "$SMPROGRAMS\ImageFlow\卸载 ImageFlow.lnk" "$INSTDIR\Uninstall.exe"
  ${Else}
    ReadRegDWORD $0 HKCU "${KEY}" "StartMenuShortcut"
    ${If} $0 == 1
      Delete "$SMPROGRAMS\ImageFlow\ImageFlow.lnk"
      Delete "$SMPROGRAMS\ImageFlow\卸载 ImageFlow.lnk"
      RMDir "$SMPROGRAMS\ImageFlow"
    ${EndIf}
  ${EndIf}
  WriteRegDWORD HKCU "${KEY}" "DesktopShortcut" $DesktopChoice
  WriteRegDWORD HKCU "${KEY}" "StartMenuShortcut" $MenuChoice
  SetErrorLevel 0
SectionEnd

Function un.onInit
  SetShellVarContext current
  ${If} ${RunningX64}
    SetRegView 64
  ${Else}
    SetRegView 32
  ${EndIf}
  !insertmacro CheckNotRunning "uninstall_"
FunctionEnd

Section "Uninstall"
  ; Delete only packaged files. Never recursively delete user files or AppData.
  nsExec::ExecToLog '"$SYSDIR\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "$INSTDIR\_internal\resources\remove_updated_files.ps1" -InstallDir "$INSTDIR"'
  Pop $0
  !include "${DELETE_MANIFEST}"
  ReadRegStr $0 HKCU "${KEY}" "InstallLocation"
  ${If} $0 == $INSTDIR
    ReadRegDWORD $0 HKCU "${KEY}" "DesktopShortcut"
    ${If} $0 == 1
      Delete "$DESKTOP\ImageFlow.lnk"
    ${EndIf}
    ReadRegDWORD $0 HKCU "${KEY}" "StartMenuShortcut"
    ${If} $0 == 1
      Delete "$SMPROGRAMS\ImageFlow\ImageFlow.lnk"
      Delete "$SMPROGRAMS\ImageFlow\卸载 ImageFlow.lnk"
      RMDir "$SMPROGRAMS\ImageFlow"
    ${EndIf}
    DeleteRegKey HKCU "${KEY}"
  ${EndIf}
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  SetErrorLevel 0
SectionEnd
