@echo off
chcp 65001 > nul
cd /d "%~dp0"
set PYTHONUTF8=1

echo Django kurulum onarimi basliyor...
if not exist ".venv\Scripts\python.exe" py -m venv .venv
call ".venv\Scripts\activate.bat"
python -m ensurepip --upgrade
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m django --version
echo.
echo Islem bitti. Simdi start_windows.bat dosyasini calistirabilirsin.
pause
