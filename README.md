# Mulyoharjo Furniture — Auto Blogger 24 Jam Pro (Gemma 3 4B Turbo Cache + Jadwal Acak 30/Hari)

Sistem otomatis penuh untuk **Mulyoharjo Furniture** (Jepara) dengan:
- **Tanpa install-install ulang:** GitHub Actions menggunakan **Turbo Cache** (binari Ollama + model [gemma3:4b](https://ollama.com/library/gemma3) + pip cache) — install hanya sekali di run pertama, run berikutnya langsung jalan.
- **Auto Push & Auto Sync 24 Jam:** Daemon ringan `sync_24jam.py` (0% beban AI di PC lokal) otomatis push foto baru dari `D:\blogger\images\` ke GitHub dan menarik hasil AI terbaru setiap 2 menit.
- **Pembagian Jadwal Acak 24 Jam (`--daily-target 30`):** Target harian (default **30 gambar/hari**) dibagi acak natural sepanjang 24 jam dan tersimpan di `daily_schedule_state.json` (aman meski PC restart; otomatis reset jadwal acak baru setiap pukul 00:00).
- **Identitas Brand & Browser:** Mulyoharjo Furniture, WhatsApp **`0822-4545-5788`**, tautan klik **`Mulyoharjofurniture`** → `https://supplierfurnituretrembesi.blogspot.com/`, dan autentikasi Google Chrome **`Profile 28`**.

## Cara Pakai (3 Langkah)
1. **Ekstrak** isi `mulyoharjo-24jam-pro.zip` langsung ke **`D:\blogger\`** (pilih **Replace**; `.env`, `credentials.json`, dan `token.json` tetap aman).
2. **Upload ulang total:** Klik dua kali **`RESET_DAN_UPLOAD_GITHUB.bat`**.
3. **Jalankan 24 jam:** Klik dua kali **`MULAI_AUTO_24JAM.bat`** *(ubah `--daily-target 30` di dalamnya jika ingin ganti target harian; atau jalankan **`PASANG_AUTOSTART_WINDOWS.bat`** sebagai Administrator agar otomatis aktif tiap PC menyala)*.
