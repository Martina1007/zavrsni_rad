@echo off
cd /d "%~dp0"

set "ADB=%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe"
if exist "%ADB%" (
  echo Povezujem spojeni mobitel preko USB-a (port 8000)...
  "%ADB%" reverse tcp:8000 tcp:8000 >nul 2>&1
  if %errorlevel%==0 (
    echo [OK] Mobitel je povezan na port 8000 preko USB kabela!
  ) else (
    echo [INFO] Mobitel nije pronaden preko USB-a - AI radi za preglednik / emulator.
  )
)

echo.
echo Pokrecem ANPR (YOLOv5s + OCR) posluzitelj na portu 8000...
echo Ostavi ovaj prozor otvoren dok koristis automatsko prepoznavanje tablica.
echo.
".venv\Scripts\python.exe" anpr_server.py
pause
