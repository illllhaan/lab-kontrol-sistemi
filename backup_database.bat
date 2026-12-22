@echo off
chcp 65001 > nul
cd /d "%~dp0"
if not exist backups mkdir backups
for /f "tokens=1-4 delims=/ " %%a in ('date /t') do set d=%%a-%%b-%%c
for /f "tokens=1-2 delims=: " %%a in ('time /t') do set t=%%a%%b
if exist lab_control_django.db (
  copy lab_control_django.db backups\lab_control_django_%date:~-4%%date:~3,2%%date:~0,2%_%time:~0,2%%time:~3,2%.db
  echo Veritabani yedegi alindi.
) else (
  echo lab_control_django.db bulunamadi.
)
pause
