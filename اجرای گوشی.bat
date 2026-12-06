@echo off
title PhoneFarm - Android Emulator
set "SDK=%LOCALAPPDATA%\Android\Sdk"
echo Starting virtual phone... please wait a few minutes.
start "" "%SDK%\emulator\emulator.exe" -avd Medium_Phone_API_36.1 -gpu host -no-snapshot-save
timeout /t 3 >nul