@echo off
chcp 437 >nul
cd /d "%~dp0"
title mcupeek

rem === Ilk acilis: Python ortami yoksa kur ===
if not exist ".venv\Scripts\mcupeek.exe" (
    echo [KURULUM] Ilk acilis - Python ortami kuruluyor, lutfen bekleyin...
    where python >nul 2>&1
    if errorlevel 1 (
        echo [HATA] Python bulunamadi. https://www.python.org/downloads/ indirin
        echo        kurarken "Add to PATH" kutusunu ISARETLEYIN.
        echo.
        pause
        exit /b 1
    )
    python -m venv .venv
    if errorlevel 1 (
        echo [HATA] venv olusturulamadi.
        pause
        exit /b 1
    )
    .venv\Scripts\python -m pip install -q -e ".[esp]"
    if errorlevel 1 (
        echo [HATA] kurulum basarisiz. internet baglantinizi kontrol edin.
        pause
        exit /b 1
    )
    echo [KURULUM] Tamam.
    echo.
)

:menu
echo.
echo ==================================================
echo     mcupeek  -  tek tikla Arduino / ESP araci
echo ==================================================
echo      1^)  Portlari goster        (kart takili mi?)
echo      2^)  Canli terminal         (monitor - canli izle)
echo      3^)  Cihaz bilgisi          (info - chip ID / MAC)
echo      4^)  PING gonder            (hizli test)
echo      5^)  Ornek sketch yukle     (PingResponder)
echo      6^)  Dosya goster           (source - ino goster)
echo      0^)  Cik
echo ==================================================
set "secim="
set /p secim=  Seciminiz: 
if not defined secim goto :cik

if "%secim%"=="1" goto :ports
if "%secim%"=="2" goto :monitor
if "%secim%"=="3" goto :info
if "%secim%"=="4" goto :ping
if "%secim%"=="5" goto :upload
if "%secim%"=="6" goto :source
if "%secim%"=="0" goto :cik
echo  Gecersiz secim, tekrar deneyin.
goto :menu

:ports
.venv\Scripts\mcupeek.exe ports
goto :duraklat

:monitor
echo Canli terminal aciliyor... Cikis icin pencereyi kapatin veya karti cikarin.
.venv\Scripts\mcupeek.exe monitor
goto :duraklat

:info
.venv\Scripts\mcupeek.exe info
goto :duraklat

:ping
echo PING gonderiliyor...
.venv\Scripts\mcupeek.exe send PING --wait 2
goto :duraklat

:upload
echo Ornek PingResponder sketch'i yuklenecek.
echo UYARI: karttaki mevcut firmware SILINECEK.
set "fqbn="
set /p fqbn=  FQBN (ENTER = esp8266:esp8266:nodemcuv2): 
if "%fqbn%"=="" set "fqbn=esp8266:esp8266:nodemcuv2"
set "port="
set /p port=  Port (ENTER = otomatik): 
if "%port%"=="" (
    .venv\Scripts\mcupeek.exe upload examples\PingResponder --fqbn %fqbn%
) else (
    .venv\Scripts\mcupeek.exe upload examples\PingResponder --fqbn %fqbn% --port %port%
)
goto :duraklat

:source
set "dizin="
set /p dizin=  Klasor yolu (ENTER = otomatik bul): 
if "%dizin%"=="" (
    .venv\Scripts\mcupeek.exe source
) else (
    .venv\Scripts\mcupeek.exe source "%dizin%"
)
goto :duraklat

:duraklat
echo.
echo ==================================================
pause
goto :menu

:cik
exit /b 0
