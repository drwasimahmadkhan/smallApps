@echo off
rem Build a portable .exe:  build.bat bulk-file-renamer   (or: build.bat all)
setlocal enabledelayedexpansion
cd /d "%~dp0"
python -m pip install -q -r requirements-dev.txt || exit /b 1
if /i "%~1"=="all" (
  for /d %%A in (apps\*) do call :build %%~nxA || exit /b 1
  exit /b 0
)
if "%~1"=="" ( echo Usage: build.bat ^<app-folder-name^>^|all & exit /b 1 )
call :build %~1
exit /b %errorlevel%

:build
echo Building %1 ...
python tools\exe_name.py %1 > "%TEMP%\sa_name.txt" || exit /b 1
set /p NAME=<"%TEMP%\sa_name.txt"
set EXTRA=
if exist "apps\%1\build_extra.txt" set /p EXTRA=<"apps\%1\build_extra.txt"
python -m PyInstaller --noconfirm --clean --onefile --windowed --name "!NAME!" --paths shared ^
  --distpath dist --workpath build\%1 --specpath build\%1 !EXTRA! "apps\%1\app.py" || exit /b 1
exit /b 0
