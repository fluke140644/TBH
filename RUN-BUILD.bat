@echo off
REM ===========================================================================
REM  RUN-BUILD.bat  --  src/*.js -> hooks/*.enc  (sadece sifreler, exe DERLEMEZ)
REM  Hook kaynaklarini (src/) duzenledikten SONRA bunu calistir.
REM  Tam derleme (exe) icin: build_panel.bat
REM ===========================================================================
CHCP 65001 > nul
setlocal

set "PY=%~dp0python\python.exe"
if not exist "%PY%" (
    echo [HATA] Gomulu Python bulunamadi: %PY%
    echo Klasoru oldugu gibi tut; python\ alt klasoru silinmemeli.
    pause & exit /b 1
)

"%PY%" "%~dp0build.py"
echo.
if not defined NOPAUSE pause
