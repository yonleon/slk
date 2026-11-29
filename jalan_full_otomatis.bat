@echo off
cd /d "%~dp0"
echo Menjalankan Full Auto Blogger (Mode Plan JSON Manual -> Upload Gambar via Email -> Publish)...
python full_auto_blogger.py --profile sultan --plan products_plan.json --upload-via-email --publish --limit 1
pause
