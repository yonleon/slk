@echo off
cd /d "%~dp0"
set "SCRIPT_DIR=%~dp0"
if "%SCRIPT_DIR:~-1%"=="\" set "SCRIPT_DIR=%SCRIPT_DIR:~0,-1%"

echo Mendaftarkan Auto-Sync 24 Jam Mulyoharjo Furniture ke Windows Task Scheduler...
schtasks /create /tn "MulyoharjoFurniture_AutoSync_24Jam" /tr "\"%SCRIPT_DIR%\MULAI_AUTO_24JAM.bat\"" /sc onlogon /rl highest /f
if %errorlevel% equ 0 (
    echo [OK] Berhasil terdaftar! Auto-Sync 24 Jam akan otomatis aktif tiap Windows menyala.
    echo      Untuk menghapus jadwal: schtasks /delete /tn "MulyoharjoFurniture_AutoSync_24Jam" /f
) else (
    echo [!] Gagal mendaftar. Klik kanan file ini lalu pilih "Run as administrator".
)
pause
