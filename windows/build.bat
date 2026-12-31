@echo off
rem Build a portable .exe:  build.bat bulk-file-renamer   (or: build.bat all)
rem A category suite (all apps of a category in one .exe):  build.bat files-folders   (or: build.bat suites)
setlocal enabledelayedexpansion
cd /d "%~dp0"
python -m pip install -q -r requirements-dev.txt || exit /b 1
if /i "%~1"=="all" (
  for /d %%A in (apps\*) do call :build %%~nxA || exit /b 1
  exit /b 0
)
if /i "%~1"=="suites" (
  for /d %%S in (suites\*) do call :build %%~nxS || exit /b 1
  exit /b 0
)
if "%~1"=="" ( echo Usage: build.bat ^<app-or-suite-folder-name^>^|all^|suites & exit /b 1 )
call :build %~1
exit /b %errorlevel%

:build
if exist "suites\%1\suite.txt" goto :suite
echo Building %1 ...
python tools\exe_name.py %1 > "%TEMP%\sa_name.txt" || exit /b 1
set /p NAME=<"%TEMP%\sa_name.txt"
set EXTRA=
if exist "apps\%1\build_extra.txt" set /p EXTRA=<"apps\%1\build_extra.txt"
python -m PyInstaller --noconfirm --clean --onefile --windowed --name "!NAME!" --paths shared ^
  --distpath dist --workpath build\%1 --specpath build\%1 !EXTRA! "apps\%1\app.py" || exit /b 1
exit /b 0

:suite
rem every member app, the union of their requirements.txt and build_extra.txt: see tools\suite_build.py
echo Building suite %1 ...
python -m pip install -q -r "suites\%1\requirements.txt" || exit /b 1
python tools\suite_build.py %1 || exit /b 1
exit /b 0
