@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "VERI=%~dp0veri"
set CIHAZ=NVIDIA
set "B=C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
if not exist "%B%" (echo Blender 5.3 bulunamadı: "%B%" & pause & exit /b 1)
echo Deneme: 10 kare. İlk çalıştırmada ekran kartı hazırlığı birkaç dakika sürebilir.
del sonuc.txt 2>nul
"%B%" -b --python-exit-code 1 -P film.py -- 21 10-12 1920 64 "%~dp0deneme" > gunluk.txt 2>&1
if errorlevel 1 goto hata
findstr /B "KART KURULDU SURE TAMAM" gunluk.txt >> sonuc.txt
"%B%" -b --python-exit-code 1 -P film.py -- 51 10-13 1920 64 "%~dp0deneme" > gunluk.txt 2>&1
if errorlevel 1 goto hata
findstr /B "KART KURULDU SURE TAMAM" gunluk.txt >> sonuc.txt
"%B%" -b --python-exit-code 1 -P film.py -- 52 12-14 1920 64 "%~dp0deneme" > gunluk.txt 2>&1
if errorlevel 1 goto hata
findstr /B "KART KURULDU SURE TAMAM" gunluk.txt >> sonuc.txt
type sonuc.txt
echo Bitti. sonuc.txt ve deneme klasörünü geri gönder.
pause
exit /b 0
:hata
type gunluk.txt
echo HATA: gunluk.txt dosyasını geri gönder.
pause
exit /b 1
