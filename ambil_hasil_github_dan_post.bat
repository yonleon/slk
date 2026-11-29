@echo off
cd /d "%~dp0"
echo ============================================================
echo   2. AMBIL HASIL AI DARI GITHUB -> POSTING KE BLOGGER
echo      (PC lokal TIDAK menjalankan AI, hanya posting ringan!)
echo ============================================================
git pull
if not exist "products_plan_ai.json" (
    echo [!] File products_plan_ai.json belum ada.
    echo     Pastikan workflow "AI Vision Scan Produk" di tab Actions GitHub sudah selesai.
    pause
    exit /b 1
)
python full_auto_blogger.py --profile sultan --plan products_plan_ai.json --upload-via-email --publish --limit 1
pause
