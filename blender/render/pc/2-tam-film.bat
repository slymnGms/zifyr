@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "VERI=%~dp0veri"
set CIHAZ=NVIDIA
set "B=C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
if not exist "%B%" (echo Blender 5.3 bulunamadı: "%B%" & pause & exit /b 1)
echo Tam film. Pencereyi kapatırsan aynı dosyayla kaldığı yerden sürer.
for /L %%p in (0,1,53) do (
  echo Plan %%p / 53
  "%B%" -b --python-exit-code 1 -P film.py -- %%p 0-999 1920 64 "%~dp0kareler" > gunluk.txt 2>&1
  if errorlevel 1 goto hata
)
echo Bitti. kareler klasörünü geri gönder.
pause
exit /b 0
:hata
type gunluk.txt
pause
exit /b 1
