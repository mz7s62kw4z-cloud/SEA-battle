Unicode true
ManifestDPIAware true
SetCompressor /SOLID lzma
SetCompressorDictSize 64

!define APPNAME "Морская баталия"
!define APPID "NavalBattle"
!define VERSION "1.0"
!define PUBLISHER "Naval Battle"
!define UNINSTKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APPID}"

Name "${APPNAME}"
OutFile "MorskayaBatalia-Setup-${VERSION}.exe"
InstallDir "$LOCALAPPDATA\Programs\${APPID}"
InstallDirRegKey HKCU "Software\${APPID}" "InstallDir"
RequestExecutionLevel user
BrandingText "${APPNAME} ${VERSION}"

VIProductVersion "1.0.0.0"
VIAddVersionKey /LANG=1049 "ProductName" "${APPNAME}"
VIAddVersionKey /LANG=1049 "FileDescription" "Установщик игры ${APPNAME}"
VIAddVersionKey /LANG=1049 "FileVersion" "${VERSION}"
VIAddVersionKey /LANG=1049 "ProductVersion" "${VERSION}"
VIAddVersionKey /LANG=1049 "LegalCopyright" "По книге О. Орлова «Кораблики и солдатики» (1989)"

!include "MUI2.nsh"
!define MUI_ICON "stage\game\assets\icon.ico"
!define MUI_UNICON "stage\game\assets\icon.ico"
!define MUI_WELCOMEFINISHPAGE_BITMAP "stage\welcome.bmp"
!define MUI_UNWELCOMEFINISHPAGE_BITMAP "stage\welcome.bmp"
!define MUI_HEADERIMAGE
!define MUI_HEADERIMAGE_RIGHT
!define MUI_HEADERIMAGE_BITMAP "stage\header.bmp"
!define MUI_ABORTWARNING

!define MUI_WELCOMEPAGE_TEXT "$(TXT_WELCOME)"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_TEXT "$(TXT_RUN)"
!define MUI_FINISHPAGE_RUN_FUNCTION RunGame
!define MUI_FINISHPAGE_SHOWREADME "$INSTDIR\game\Морская_баталия_правила.pdf"
!define MUI_FINISHPAGE_SHOWREADME_TEXT "$(TXT_RULES)"
!define MUI_FINISHPAGE_SHOWREADME_NOTCHECKED
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "Russian"
!insertmacro MUI_LANGUAGE "English"

LangString TXT_WELCOME ${LANG_RUSSIAN} "Андрею на память от брата в день рождения 21.12.2026!$\r$\n$\r$\nМастер установит игру «Морская баталия» — игру в кораблики по книге О. Орлова «Кораблики и солдатики».$\r$\n$\r$\nПрава администратора не нужны: игра ставится только для текущего пользователя.$\r$\n$\r$\nНажмите «Далее», чтобы продолжить."
LangString TXT_WELCOME ${LANG_ENGLISH} "Андрею на память от брата в день рождения 21.12.2026!$\r$\n$\r$\nThis wizard will install Naval Battle — the ship game from O. Orlov's book.$\r$\n$\r$\nNo administrator rights are needed: the game is installed for the current user only.$\r$\n$\r$\nClick Next to continue."
LangString TXT_RUN ${LANG_RUSSIAN} "Запустить игру"
LangString TXT_RUN ${LANG_ENGLISH} "Launch the game"
LangString TXT_RULES ${LANG_RUSSIAN} "Открыть правила (PDF)"
LangString TXT_RULES ${LANG_ENGLISH} "Open the rules (PDF)"
LangString SEC_GAME ${LANG_RUSSIAN} "Игра"
LangString SEC_GAME ${LANG_ENGLISH} "Game"
LangString SEC_DESK ${LANG_RUSSIAN} "Ярлык на рабочем столе"
LangString SEC_DESK ${LANG_ENGLISH} "Desktop shortcut"
LangString LNK_SERVER ${LANG_RUSSIAN} "Сервер для игры по сети"
LangString LNK_SERVER ${LANG_ENGLISH} "Network game server"
LangString LNK_RULES ${LANG_RUSSIAN} "Правила игры"
LangString LNK_RULES ${LANG_ENGLISH} "Game rules"
LangString LNK_UNINST ${LANG_RUSSIAN} "Удалить игру"
LangString LNK_UNINST ${LANG_ENGLISH} "Uninstall"

!define PYW '"$INSTDIR\runtime\pythonw.exe"'
!define GAMEARGS '-E -s "$INSTDIR\game\main.py"'

Section "!$(SEC_GAME)" SecGame
  SectionIn RO
  ; старая версия удаляется целиком, чтобы не осталось лишних файлов
  RMDir /r "$INSTDIR\runtime"
  RMDir /r "$INSTDIR\game\ui"
  RMDir /r "$INSTDIR\game\net"
  RMDir /r "$INSTDIR\game\game"
  SetOutPath "$INSTDIR\runtime"
  File /r "stage\runtime\*.*"
  SetOutPath "$INSTDIR\game"
  File /r "stage\game\*.*"

  SetOutPath "$INSTDIR\game"
  CreateDirectory "$SMPROGRAMS\${APPNAME}"
  CreateShortcut "$SMPROGRAMS\${APPNAME}\${APPNAME}.lnk" ${PYW} '${GAMEARGS}' "$INSTDIR\game\assets\icon.ico" 0
  CreateShortcut "$SMPROGRAMS\${APPNAME}\$(LNK_SERVER).lnk" '"$INSTDIR\runtime\python.exe"' '-E -s -m net.server --port 5577' "$INSTDIR\game\assets\icon.ico" 0
  CreateShortcut "$SMPROGRAMS\${APPNAME}\$(LNK_RULES).lnk" "$INSTDIR\game\Морская_баталия_правила.pdf"
  CreateShortcut "$SMPROGRAMS\${APPNAME}\$(LNK_UNINST).lnk" "$INSTDIR\Uninstall.exe"

  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "Software\${APPID}" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTKEY}" "DisplayName" "${APPNAME}"
  WriteRegStr HKCU "${UNINSTKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNINSTKEY}" "Publisher" "${PUBLISHER}"
  WriteRegStr HKCU "${UNINSTKEY}" "DisplayIcon" "$INSTDIR\game\assets\icon.ico"
  WriteRegStr HKCU "${UNINSTKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${UNINSTKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINSTKEY}" "NoRepair" 1
  WriteRegDWORD HKCU "${UNINSTKEY}" "EstimatedSize" 92000
SectionEnd

Section "$(SEC_DESK)" SecDesk
  SetOutPath "$INSTDIR\game"
  CreateShortcut "$DESKTOP\${APPNAME}.lnk" ${PYW} '${GAMEARGS}' "$INSTDIR\game\assets\icon.ico" 0
SectionEnd

Function .onInit
  !insertmacro MUI_LANGDLL_DISPLAY
FunctionEnd

Function RunGame
  SetOutPath "$INSTDIR\game"
  Exec '${PYW} ${GAMEARGS}'
FunctionEnd

Section "Uninstall"
  Delete "$DESKTOP\${APPNAME}.lnk"
  RMDir /r "$SMPROGRAMS\${APPNAME}"
  RMDir /r "$INSTDIR\runtime"
  ; карты пользователя (папка maps) сохраняются
  RMDir /r "$INSTDIR\game\ui"
  RMDir /r "$INSTDIR\game\net"
  RMDir /r "$INSTDIR\game\game"
  RMDir /r "$INSTDIR\game\assets"
  RMDir /r "$INSTDIR\game\__pycache__"
  Delete "$INSTDIR\game\*.py"
  Delete "$INSTDIR\game\*.md"
  Delete "$INSTDIR\game\*.txt"
  Delete "$INSTDIR\game\*.pdf"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR\game\maps"
  RMDir "$INSTDIR\game"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "${UNINSTKEY}"
  DeleteRegKey HKCU "Software\${APPID}"
SectionEnd
