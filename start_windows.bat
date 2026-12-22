@echo off
chcp 65001 > nul
cd /d "%~dp0"
set PYTHONUTF8=1

echo ==========================================
echo Laboratuvar Kontrol Sistemi - Django V3 Pro
echo ==========================================
echo.

echo Sanal Python ortami kontrol ediliyor...
if not exist ".venv\Scripts\python.exe" (
  echo .venv olusturuluyor...
  py -m venv .venv
  if errorlevel 1 (
    echo Python sanal ortam olusturulamadi. Python kurulumunu kontrol et.
    pause
    exit /b 1
  )
)

echo.
echo Sanal ortam aktif ediliyor...
call ".venv\Scripts\activate.bat"
if errorlevel 1 (
  echo Sanal ortam acilamadi.
  pause
  exit /b 1
)

echo.
echo pip hazirlaniyor...
python -m ensurepip --upgrade
python -m pip install --upgrade pip

echo.
echo Gerekli Python paketleri kuruluyor...
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo Paket kurulumu basarisiz oldu. Internet baglantisini ve Python kurulumunu kontrol et.
  pause
  exit /b 1
)

echo.
echo Django kurulumu kontrol ediliyor...
python -m django --version
if errorlevel 1 (
  echo Django hala bulunamadi. Paket kurulumu basarisiz.
  pause
  exit /b 1
)

echo.
echo Veritabani hazirlaniyor...
python manage.py makemigrations accounts labs faults notifications
if errorlevel 1 (
  echo makemigrations basarisiz oldu.
  pause
  exit /b 1
)
python manage.py migrate
if errorlevel 1 (
  echo migrate basarisiz oldu.
  pause
  exit /b 1
)
python manage.py seed_demo
if errorlevel 1 (
  echo seed_demo basarisiz oldu.
  pause
  exit /b 1
)
python manage.py backup_db --silent

echo.
echo Sistem baslatiliyor...
echo Adres: http://127.0.0.1:8000
echo.
python manage.py runserver 127.0.0.1:8000
pause
