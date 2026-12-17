@echo off
chcp 65001 >nul
setlocal
set PYTHONIOENCODING=utf-8
set "KT=%~dp0tools\ko-tools"
set "TOOL=%KT%\ko-tool.py"
set "WORKFILE=%~dp0translation\ko-work.jsonl"
rem Korean text lives in tools\ko-tools\ko-tool-*.txt (cmd mis-reads UTF-8 inside batch files).
rem Game folder = nearest parent that contains BepInEx (found relative to this file, so the tool can be moved).
set "GAME=%~dp0"
:findgame
if exist "%GAME%BepInEx\plugins\Reus2KR\ko.csv" goto gamefound
for %%I in ("%GAME%..") do set "NEXT=%%~fI\"
if "%NEXT%"=="%GAME%" goto gamemissing
set "GAME=%NEXT%"
goto findgame
:gamemissing
echo BepInEx\plugins\Reus2KR\ko.csv not found above %~dp0
pause
exit /b 1
:gamefound

where python >nul 2>nul
if errorlevel 1 (
  call :show "%KT%\ko-tool-nopython.txt"
  pause
  exit /b 1
)

:menu
call :show "%KT%\ko-tool-menu.txt"
set "choice="
set /p "choice=" || exit /b 0
if "%choice%"=="1" python "%TOOL%" status
if "%choice%"=="2" python "%TOOL%" diff --limit 60
if "%choice%"=="3" python "%TOOL%" import --dry-run
if "%choice%"=="4" python "%TOOL%" import
if "%choice%"=="5" goto dosync
if "%choice%"=="6" goto doexport
if "%choice%"=="7" python "%TOOL%" verify
if "%choice%"=="8" start "" notepad "%WORKFILE%"
if "%choice%"=="9" goto dovalidate
if "%choice%"=="0" exit /b 0
goto menu

:dosync
python "%TOOL%" sync
if errorlevel 1 goto syncfail
python "%TOOL%" import
if errorlevel 1 goto syncfail
copy /y "%~dp0translation\ko_current.csv" "%~dp0translation\ko_current.prev.csv" >nul
copy /y "%GAME%BepInEx\plugins\Reus2KR\ko.csv" "%~dp0translation\ko_current.csv" >nul
call :show "%KT%\ko-tool-mirrordone.txt"
goto menu
:syncfail
call :show "%KT%\ko-tool-mirrorfail.txt"
goto menu

:doexport
python "%TOOL%" export
if errorlevel 1 (
  call :show "%KT%\ko-tool-exportstop.txt"
  set "force="
  set /p "force=" || goto menu
  if /i "%force%"=="y" python "%TOOL%" export --force
)
goto menu

:dovalidate
for %%F in ("%~dp0*.ps1") do powershell -NoProfile -ExecutionPolicy Bypass -File "%%F"
goto menu

:show
powershell -NoProfile -Command "[Console]::OutputEncoding=[Text.Encoding]::UTF8; [Console]::Write([IO.File]::ReadAllText('%~1',[Text.Encoding]::UTF8))"
exit /b 0
