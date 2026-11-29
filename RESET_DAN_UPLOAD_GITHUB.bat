@echo off
cd /d "%~dp0"
echo ============================================================
echo   ROMBAK DAN UPLOAD ULANG TOTAL - MULYOHARJO FURNITURE
echo   Model AI: gemma3:4b Turbo Cache - Target: 30 per hari Acak
echo   File .env, credentials.json, token.json, simpan2 AMAN
echo ============================================================
echo.

git branch -D clean-mulyoharjo-gemma3 >nul 2>nul
git checkout --orphan clean-mulyoharjo-gemma3
git rm -rf --cached . >nul 2>nul
git add .
git status --short
echo.
git commit -m "rebuild: Mulyoharjo Furniture + gemma3:4b Turbo Cache + Auto-Sync 24 Jam"
git branch -M main
git push -u origin main --force

echo.
if errorlevel 1 (
    echo [GAGAL] Push gagal, lihat pesan error di atas.
) else (
    echo [SELESAI] Berhasil upload ulang ke https://github.com/yonleon/slk
)
pause
