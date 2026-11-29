@echo off
cd /d "%~dp0"
echo ============================================================
echo   AUTO UPLOAD GAMBAR + PUBLISH BLOGGER VIA SELENIUM
echo   Mulyoharjo Furniture - Profil Bot Terpisah (Bebas Bentrok Chrome)
echo ============================================================
echo.
python -c "import selenium" >nul 2>nul
if errorlevel 1 (
    echo Memasang paket selenium...
    pip install selenium
)
git pull --rebase --autostash origin main
python blogger_selenium_auto_upload.py --plan products_plan_ai.json --profile mulyoharjo --limit 1
echo.
pause
