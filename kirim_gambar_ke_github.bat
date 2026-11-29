@echo off
cd /d "%~dp0"
echo ============================================================
echo   1. KIRIM GAMBAR BARU KE GITHUB -> BIAR KOMPUTER GITHUB
echo      YANG MENJALANKAN AI VISION (0%% BEBAN PC LOKAL!)
echo ============================================================
git add images/
git commit -m "upload foto produk baru untuk dibaca AI di GitHub"
git push
echo.
echo [OK] Foto sudah terkirim ke GitHub!
echo      Buka tab "Actions" di repositori GitHub kamu untuk memantau
echo      proses AI membaca gambar (biasanya 1-3 menit).
echo      Setelah selesai, jalankan: ambil_hasil_github_dan_post.bat
pause
