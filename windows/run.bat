@echo off
rem Run a smallApps Windows app or suite from source:  run.bat bulk-file-renamer   (or: run.bat files-folders)
if "%~1"=="" ( echo Usage: run.bat ^<app-or-suite-folder-name^> & dir /b apps suites & exit /b 1 )
set PYTHONPATH=%~dp0shared
if exist "%~dp0suites\%~1\suite.txt" ( pushd "%~dp0suites\%~1" ) else ( pushd "%~dp0apps\%~1" || exit /b 1 )
python app.py
popd
