@echo off
title PhoneFarm - Site Check
cd /d "%~dp0"
set /p URL=Site URL (with https://) :
set /p Q=Search term inside the site (empty = no search) :
if "%Q%"=="" (node check.mjs %URL%) else (node check.mjs %URL% --search "%Q%")
for /f "delims=" %%d in ('dir /b /ad /o-n reports') do (start "" "reports\%%d\index.html" & goto :done)
:done
pause