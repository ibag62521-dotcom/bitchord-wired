Unicode true
RequestExecutionLevel user
Name "BitChord Link"
OutFile "BitChord-Link-1.11.0.5-MultiServer-win-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\BitChord-Link"
SetCompressor /FINAL zlib
ShowInstDetails show
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles
Section
 SetOutPath "$INSTDIR"
 File /r "app\*.*"
 WriteUninstaller "$INSTDIR\Uninstall.exe"
 CreateShortcut "$DESKTOP\BitChord Link.lnk" "$INSTDIR\BitChord Link.exe"
 CreateShortcut "$SMPROGRAMS\BitChord Link.lnk" "$INSTDIR\BitChord Link.exe"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\BitChordLink" "DisplayName" "BitChord Link"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\BitChordLink" "UninstallString" '"$INSTDIR\Uninstall.exe"'
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\BitChordLink" "DisplayVersion" "1.11.0.5"
SectionEnd
Section "Uninstall"
 Delete "$DESKTOP\BitChord Link.lnk"
 Delete "$SMPROGRAMS\BitChord Link.lnk"
 DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\BitChordLink"
 !include "remove.nsh"
 Delete "$INSTDIR\Uninstall.exe"
 RMDir "$INSTDIR"
SectionEnd
