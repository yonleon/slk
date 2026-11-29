@echo off
cd /d "%~dp0"
title AUTO-SYNC 24 JAM v3.0 - MULYOHARJO FURNITURE (GitHub Data + Selenium)
echo ============================================================
echo   AUTO-SYNC 24 JAM v3.0 - MULYOHARJO FURNITURE
echo   GitHub : Khusus Olah Data AI (Gemma 3 4B, Tanpa Email/SMTP)
echo   Lokal  : Auto Upload Langsung via Selenium (30/hari Acak)
echo ============================================================
python -c "import selenium" >nul 2>nul
if errorlevel 1 (
    echo Memasang paket selenium...
    pip install selenium
)
python sync_24jam.py --profile mulyoharjo --daily-target 30 --start-hour 0 --end-hour 24 --sync-interval 120
pause
