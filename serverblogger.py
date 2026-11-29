import time
from playwright.sync_api import sync_playwright

# Ganti dengan ID Blog Anda (bisa dilihat di URL dashboard blogger)
BLOG_ID = "1234567890123456789"
IMAGE_PATH = "path/ke/foto-anda.jpg"
USER_DATA_DIR = "./chrome_profile"  # Folder tempat sesi login Google tersimpan

def upload_to_blogger(image_path):
    with sync_playwright() as p:
        # Gunakan persistent context agar sesi login Google tetap aktif
        browser = p.chromium.launch_persistent_context(
            user_data_dir=USER_DATA_DIR,
            headless=False  # Ubah ke True jika sesi login sudah stabil & siap jalan di background
        )
        page = browser.new_page()
        
        # 1. Buka halaman buat postingan baru
        page.goto(f"https://blogger.com{BLOG_ID}/new")
        page.wait_for_load_state("networkidle")

        # 2. Klik ikon "Sisipkan gambar" di toolbar editor
        # Selector aria-label menyesuaikan bahasa akun Google Anda ("Sisipkan gambar" atau "Insert image")
        insert_img_btn = page.locator('[aria-label="Sisipkan gambar"], [aria-label="Insert image"]').first
        insert_img_btn.click()

        # 3. Klik opsi "Upload dari komputer"
        upload_menu = page.locator('text="Upload dari komputer", text="Upload from computer"').first
        upload_menu.click()

        # 4. Tangani iframe dialog upload Google Picker
        # Google Picker muncul di dalam iframe dinamis
        picker_frame = page.frame_locator('iframe.picker-frame').last
        
        # Set file langsung ke elemen <input type="file"> di dalam iframe
        file_input = picker_frame.locator('input[type="file"]')
        file_input.set_input_files(image_path)

        # 5. Tunggu proses upload selesai dan klik tombol "Pilih" / "Select"
        select_btn = picker_frame.locator('button:has-text("Pilih"), button:has-text("Select")').first
        select_btn.wait_for(state="visible", timeout=30000)
        select_btn.click()

        # 6. Ambil URL gambar yang sudah masuk ke dalam editor
        # Editor teks Blogger berada di dalam iframe
        editor_frame = page.frame_locator('iframe.editable').first
        uploaded_img = editor_frame.locator('img[src*="://googleusercontent.com"]').first
        uploaded_img.wait_for(state="visible", timeout=15000)
        
        image_url = uploaded_img.get_attribute("src")
        print("Berhasil! URL Server Blogger:", image_url)

        browser.close()
        return image_url

if __name__ == "__main__":
    url_hasil = upload_to_blogger(IMAGE_PATH)
