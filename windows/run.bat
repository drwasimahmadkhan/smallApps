@echo off
rem Run a smallApps Windows app from source:  run.bat bulk-file-renamer
if "%~1"=="" ( echo Usage: run.bat ^<app-folder-name^> & dir /b apps & exit /b 1 )
set PYTHONPATH=%~dp0shared
pushd "%~dp0apps\%~1" || exit /b 1
python app.py
popd
