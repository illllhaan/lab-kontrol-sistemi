@echo off
chcp 65001 > nul
cd /d "%~dp0"
set PYTHONUTF8=1

echo ==========================================
echo Laboratuvar Kontrol Sistemi - Okul Agi Modu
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

call ".venv\Scripts\activate.bat"
python -m ensurepip --upgrade
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo Paket kurulumu basarisiz oldu.
  pause
  exit /b 1
)

python manage.py makemigrations accounts labs faults notifications
python manage.py migrate
python manage.py seed_demo

echo.
echo Bu mod okul agindaki diger bilgisayarlardan erisim icindir.
echo Bu bilgisayarin IP adresini ogrenmek icin baska bir CMD'de ipconfig yaz.
echo Ornek adres: http://BILGISAYAR-IP:8000
echo.
echo Sunucu baslatiliyor: 0.0.0.0:8000
echo.
python manage.py runserver 0.0.0.0:8000
pause
