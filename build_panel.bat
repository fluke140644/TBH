@echo off
REM ==========================================================================
REM  build_panel.bat -- Konsolsuz GUI trainer'i derler
REM    1) src/*.js -> hooks/*.enc  (agent.enc dahil)
REM    2) panel.py -> dist\TBH-Trainer.exe  (onefile, KONSOLSUZ)
REM
REM  Python KLASORE GOMULU geliyor (.\python) -- ayrica kurulum GEREKMEZ.
REM  Gerekli kutuphaneler (frida, cryptography, pyinstaller, tkinter) icinde.
REM  ONEMLI: Once acik TBH-Trainer.exe varsa KAPAT (dosya kilidi).
REM ==========================================================================
CHCP 65001 > nul
setlocal
cd /d "%~dp0"

set "PY=%~dp0python\python.exe"
if not exist "%PY%" (
    echo [HATA] Gomulu Python bulunamadi: %PY%
    echo Klasoru oldugu gibi tut; python\ alt klasoru silinmemeli.
    pause & exit /b 1
)

echo [0/2] Acik TBH-Trainer kapatiliyor (dosya kilidi onleme)...
taskkill /F /IM TBH-Trainer.exe >nul 2>&1

echo [1/2] Hook'lar sifreleniyor (agent.enc dahil)...
"%PY%" build.py
if errorlevel 1 ( echo build.py HATA & pause & exit /b 1 )

echo.
echo [2/2] Konsolsuz exe derleniyor (ilk derleme birkac dakika surebilir)...
"%PY%" -m PyInstaller --noconfirm --onefile --noupx --noconsole --name "TBH-Trainer" ^
    --add-data "%~dp0hooks;hooks" ^
    --add-data "%~dp0data;data" ^
    --collect-all frida --collect-all cryptography ^
    --distpath "%~dp0dist" --workpath "%~dp0build" --specpath "%~dp0." ^
    "%~dp0panel.py"

echo.
if exist "%~dp0dist\TBH-Trainer.exe" (
    echo === BASARILI === dist\TBH-Trainer.exe  - konsolsuz, tek dosya
) else (
    echo [HATA] EXE olusmadi. Yukaridaki hataya bak.
    echo Ipucu: dist\TBH-Trainer.exe acik/calisiyorsa kapat, tekrar dene.
)
echo.
pause
