# -*- coding: utf-8 -*-
"""
BLOGGER SELENIUM AUTO IMAGE UPLOAD + FULL SEO PUBLISHER (v1.0 — Mulyoharjo Furniture)
Solusi 100% BEBAS BLOKIR EMAIL (tanpa Post-by-Email / SMTP Gmail):
1. Membuka Blogger Editor langsung memakai Google Chrome `Profile 28` milik Anda.
2. Otomatis rename file gambar ke slug SEO (`pintu (1).webp` -> `daun-pintu-kayu-jati-ukir.webp`).
3. Klik New Post -> Insert Image -> Upload from Computer -> kirim file langsung ke `<input type="file">`
   di dalam iframe Google Picker -> klik Select -> tunggu gambar masuk ke editor.
4. Ekstrak URL asli server Blogger (`blogger.googleusercontent.com/...`), susun HTML Full SEO
   Mulyoharjo Furniture (Alt/Title produk, Tabel Spesifikasi, Schema.org, WhatsApp 0822-4545-5788,
   link Mulyoharjofurniture -> https://supplierfurnituretrembesi.blogspot.com/), isi Judul & Label
   khusus nama barang saja (`Pintu`, `Lemari`, `Meja Makan`, dll.), lalu Publish (atau Draft).
5. Pindahkan foto ke `images_posted/` & catat ke `posted_log.json`, `image_urls_map.json`, dan `posted_manifest.json`.
"""

import argparse
import datetime
import json
import os
from pathlib import Path
import random
import re
import sys
import time

from selenium import webdriver
from selenium.common.exceptions import (
    ElementClickInterceptedException,
    NoSuchElementException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

import full_auto_blogger as fab

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_USER_DATA_DIR = str(BASE_DIR / "chrome_bot_profile")
DEFAULT_CHROME_EXE = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
MANIFEST_FILE = BASE_DIR / "posted_manifest.json"


def build_chrome_driver(
    user_data_dir: str,
    profile_dir: str,
    debugger_address: str = "",
    headless: bool = False,
) -> webdriver.Chrome:
    opts = Options()
    if debugger_address:
        # Mode attach ke Chrome yang sudah terbuka dengan --remote-debugging-port=9222
        opts.add_experimental_option("debuggerAddress", debugger_address)
        return webdriver.Chrome(options=opts)

    if os.path.exists(DEFAULT_CHROME_EXE):
        opts.binary_location = DEFAULT_CHROME_EXE
    Path(user_data_dir).mkdir(parents=True, exist_ok=True)
    opts.add_argument(f"--user-data-dir={user_data_dir}")
    opts.add_argument(f"--profile-directory={profile_dir}")
    opts.add_argument("--no-first-run")
    opts.add_argument("--no-default-browser-check")
    opts.add_argument("--start-maximized")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_experimental_option("useAutomationExtension", False)
    if headless:
        opts.add_argument("--headless=new")

    try:
        return webdriver.Chrome(options=opts)
    except WebDriverException as exc:
        raise RuntimeError(
            f"Gagal membuka Chrome Profile '{profile_dir}'. "
            "TUTUP dulu semua jendela Google Chrome yang sedang terbuka di Windows (termasuk ikon tray), "
            f"lalu jalankan ulang skrip ini. Detail: {exc}"
        ) from exc


def safe_click(driver: webdriver.Chrome, elem) -> None:
    try:
        elem.click()
    except ElementClickInterceptedException:
        driver.execute_script("arguments[0].click();", elem)


def find_first_visible(driver: webdriver.Chrome, locators: list[tuple[str, str]], timeout: int = 12):
    deadline = time.time() + timeout
    while time.time() < deadline:
        for by, sel in locators:
            try:
                elems = driver.find_elements(by, sel)
                for el in elems:
                    if el.is_displayed():
                        return el
            except Exception:
                pass
        time.sleep(0.4)
    return None


def click_new_post(driver: webdriver.Chrome, blog_id: str) -> None:
    posts_url = f"https://www.blogger.com/blog/posts/{blog_id}"
    driver.get(posts_url)
    time.sleep(3)

    if "accounts.google.com" in (driver.current_url or "") or "blogger.com/about" in (driver.current_url or ""):
        print("\n[LOGIN 1 KALI SAJA] Silakan login ke akun Google Blogger di jendela Chrome yang terbuka.")
        print("                   Sesi login akan tersimpan permanen di chrome_bot_profile (maks. tunggu 3 menit)...")
        WebDriverWait(driver, 180).until(lambda d: "blogger.com/blog/" in (d.current_url or ""))
        driver.get(posts_url)
        time.sleep(3)

    new_post_btn = find_first_visible(
        driver,
        [
            (By.XPATH, "//span[contains(., 'Postingan Baru') or contains(., 'New Post')]/ancestor::div[@role='button'][1]"),
            (By.XPATH, "//div[@role='button' and (@aria-label='Postingan Baru' or @aria-label='New Post')]"),
            (By.CSS_SELECTOR, "div[role='button'][aria-label*='Post'], div[role='button'][aria-label*='Postingan']"),
        ],
        timeout=20,
    )
    if new_post_btn is None:
        raise RuntimeError("Tombol 'Postingan Baru / New Post' tidak ditemukan di dashboard Blogger.")
    safe_click(driver, new_post_btn)

    # Tunggu halaman editor terbuka
    WebDriverWait(driver, 25).until(lambda d: "/blog/post/edit/" in (d.current_url or ""))
    time.sleep(2.5)


def upload_image_in_blogger_editor(driver: webdriver.Chrome, image_path: Path, timeout: int = 60) -> None:
    """Klik Sisipkan Gambar -> Upload dari Komputer -> kirim path file ke input[type=file] di iframe Picker -> klik Pilih."""
    abs_path = str(image_path.resolve())

    # 1. Klik tombol Insert image di toolbar editor
    insert_img_btn = find_first_visible(
        driver,
        [
            (By.XPATH, "//div[@role='button' and (contains(@aria-label,'Sisipkan gambar') or contains(@aria-label,'Insert image'))]"),
            (By.XPATH, "//button[contains(@aria-label,'Sisipkan gambar') or contains(@aria-label,'Insert image')]"),
            (By.CSS_SELECTOR, "[data-tooltip*='gambar'], [data-tooltip*='image']"),
        ],
        timeout=15,
    )
    if insert_img_btn is None:
        raise RuntimeError("Tombol 'Sisipkan gambar / Insert image' tidak ditemukan di toolbar Blogger.")
    safe_click(driver, insert_img_btn)
    time.sleep(1.0)

    # 2. Klik menu "Upload dari komputer / Upload from computer"
    upload_menu = find_first_visible(
        driver,
        [
            (By.XPATH, "//*[self::span or self::div][contains(text(),'Upload dari komputer') or contains(text(),'Upload from computer')]"),
            (By.XPATH, "//div[@role='menuitem'][contains(.,'komputer') or contains(.,'computer')]"),
        ],
        timeout=12,
    )
    if upload_menu is None:
        raise RuntimeError("Menu 'Upload dari komputer / Upload from computer' tidak muncul.")
    safe_click(driver, upload_menu)
    time.sleep(2.0)

    # 3. Cari <input type="file"> di dokumen utama maupun di dalam iframe Google Picker
    file_input = None
    switched_iframe = False
    deadline = time.time() + 20
    while time.time() < deadline and file_input is None:
        driver.switch_to.default_content()
        inputs = driver.find_elements(By.CSS_SELECTOR, "input[type='file']")
        if inputs:
            file_input = inputs[0]
            break

        iframes = driver.find_elements(By.TAG_NAME, "iframe")
        for fr in iframes:
            try:
                driver.switch_to.default_content()
                driver.switch_to.frame(fr)
                sub_inputs = driver.find_elements(By.CSS_SELECTOR, "input[type='file']")
                if sub_inputs:
                    file_input = sub_inputs[0]
                    switched_iframe = True
                    break
            except Exception:
                continue
        if file_input is None:
            time.sleep(0.6)

    if file_input is None:
        driver.switch_to.default_content()
        raise RuntimeError("Elemen <input type='file'> di dialog Upload Blogger tidak ditemukan.")

    print(f"      [SELENIUM] Mengunggah file: {image_path.name} ...")
    file_input.send_keys(abs_path)

    # 4. Tunggu tombol "Pilih / Select" aktif setelah upload selesai, lalu klik
    select_btn = None
    wait_end = time.time() + timeout
    while time.time() < wait_end:
        # Cek di frame saat ini dulu, lalu default_content
        candidates = driver.find_elements(
            By.XPATH,
            "//div[@role='button' and (normalize-space()='Pilih' or normalize-space()='Select')] | "
            "//button[normalize-space()='Pilih' or normalize-space()='Select'] | "
            "//span[normalize-space()='Pilih' or normalize-space()='Select']/ancestor::div[@role='button'][1]",
        )
        for btn in candidates:
            try:
                disabled = btn.get_attribute("aria-disabled")
                if btn.is_displayed() and disabled != "true":
                    select_btn = btn
                    break
            except Exception:
                pass
        if select_btn is not None:
            break
        time.sleep(0.8)

    if select_btn is not None:
        safe_click(driver, select_btn)
        time.sleep(2.5)
    elif switched_iframe:
        driver.switch_to.default_content()
        # Cek jika tombol Pilih berada di luar iframe
        outer_btn = find_first_visible(
            driver,
            [
                (By.XPATH, "//span[normalize-space()='Pilih' or normalize-space()='Select']/ancestor::div[@role='button'][1]"),
                (By.XPATH, "//button[normalize-space()='Pilih' or normalize-space()='Select']"),
            ],
            timeout=10,
        )
        if outer_btn is not None:
            safe_click(driver, outer_btn)
            time.sleep(2.5)

    driver.switch_to.default_content()
    time.sleep(1.2)

    # 5. Jika editor sudah di mode Tampilan HTML, Blogger menampilkan popup "Pilih tata letak." -> pilih Ukuran asli & klik Oke (data-id="EBS5u")
    layout_ok_btn = find_first_visible(
        driver,
        [
            (By.CSS_SELECTOR, "div[role='dialog'] div[role='button'][data-id='EBS5u']"),
            (By.XPATH, "//div[@role='dialog']//span[normalize-space()='Oke' or normalize-space()='OKE' or normalize-space()='OK']/ancestor::div[@role='button'][1]"),
            (By.XPATH, "//button[normalize-space()='Oke' or normalize-space()='OKE' or normalize-space()='OK']"),
        ],
        timeout=8,
    )
    if layout_ok_btn is not None:
        # Opsional pilih Ukuran asli (data-value="original") dan Tengah (data-value="center")
        for radio_sel in ("div[role='dialog'] div[role='radio'][data-value='original']", "div[role='dialog'] div[role='radio'][data-value='center']"):
            radio_el = find_first_visible(driver, [(By.CSS_SELECTOR, radio_sel)], timeout=2)
            if radio_el is not None:
                safe_click(driver, radio_el)
                time.sleep(0.2)
        print("      [SELENIUM] Klik 'Oke' (data-id=EBS5u) pada dialog Pilih tata letak...")
        safe_click(driver, layout_ok_btn)
        time.sleep(2.0)


def switch_to_html_view_and_extract_urls(driver: webdriver.Chrome) -> tuple[list[str], object]:
    """Beralih ke mode Tampilan HTML (jika belum), ambil URL googleusercontent.com, dan kembalikan (urls, editor)."""
    already_html = driver.execute_script("return Boolean(document.querySelector('.CodeMirror'));")
    if not already_html:
        # Klik tombol dropdown mode tampilan (ikon pensil di kiri toolbar)
        mode_btn = find_first_visible(
            driver,
            [
                (By.XPATH, "//div[@role='button' and (contains(@aria-label,'Tampilan') or contains(@aria-label,'view') or contains(@aria-label,'Compose'))]"),
                (By.CSS_SELECTOR, "div[role='button'][aria-label*='HTML'], div[role='button'][aria-label*='Tampilan']"),
            ],
            timeout=10,
        )
        if mode_btn is not None:
            safe_click(driver, mode_btn)
            time.sleep(0.8)
            html_opt = find_first_visible(
                driver,
                [
                    (By.XPATH, "//*[contains(text(),'Tampilan HTML') or contains(text(),'HTML view')]"),
                ],
                timeout=6,
            )
            if html_opt is not None:
                safe_click(driver, html_opt)
                time.sleep(1.5)

    # Ambil isi HTML dari CodeMirror / textarea
    raw_html = ""
    editor_el = None
    for _ in range(15):
        raw_html = driver.execute_script(
            """
            const cm = document.querySelector('.CodeMirror');
            if (cm && cm.CodeMirror) return cm.CodeMirror.getValue();
            const ta = document.querySelector('textarea[aria-label*="HTML"], textarea.editable');
            if (ta) return ta.value;
            return document.body.innerHTML;
            """
        ) or ""
        urls = fab.extract_blogger_image_urls(raw_html, raise_if_empty=False)
        if urls:
            return urls, editor_el
        time.sleep(1.0)

    raise RuntimeError("URL gambar googleusercontent.com belum ditemukan di Tampilan HTML Blogger.")


def set_html_content_in_editor(driver: webdriver.Chrome, html_str: str) -> None:
    ok = driver.execute_script(
        """
        const html = arguments[0];
        const cm = document.querySelector('.CodeMirror');
        if (cm && cm.CodeMirror) {
            cm.CodeMirror.setValue(html);
            cm.CodeMirror.save();
            return true;
        }
        const ta = document.querySelector('textarea[aria-label*="HTML"], textarea');
        if (ta) {
            ta.focus();
            ta.value = html;
            ta.dispatchEvent(new Event('input', { bubbles: true }));
            ta.dispatchEvent(new Event('change', { bubbles: true }));
            return true;
        }
        return false;
        """,
        html_str,
    )
    if not ok:
        raise RuntimeError("Gagal menyisipkan HTML SEO ke editor Blogger.")
    time.sleep(1.0)


def fill_title_and_labels(driver: webdriver.Chrome, title: str, labels: list[str], meta_desc: str = "") -> None:
    # 1. Isi Judul
    title_input = find_first_visible(
        driver,
        [
            (By.CSS_SELECTOR, "input[aria-label='Judul'], input[aria-label='Title']"),
            (By.XPATH, "//input[contains(@aria-label,'Judul') or contains(@aria-label,'Title')]"),
        ],
        timeout=12,
    )
    if title_input is None:
        raise RuntimeError("Kolom Judul artikel Blogger tidak ditemukan.")
    safe_click(driver, title_input)
    title_input.send_keys(Keys.CONTROL + "a")
    title_input.send_keys(title)
    time.sleep(0.5)

    # 2. Isi Label (khusus nama barang saja, dipisah koma)
    if labels:
        label_str = ", ".join(labels)
        label_input = find_first_visible(
            driver,
            [
                (By.CSS_SELECTOR, "textarea[aria-label*='Label'], input[aria-label*='Label']"),
                (By.XPATH, "//*[contains(@aria-label,'Pisahkan label') or contains(@aria-label,'Separate labels')]"),
            ],
            timeout=8,
        )
        if label_input is not None:
            safe_click(driver, label_input)
            label_input.send_keys(Keys.CONTROL + "a")
            label_input.send_keys(label_str)
            time.sleep(0.5)

    # 3. Isi Deskripsi Penelusuran (Search Description) jika panelnya tersedia
    if meta_desc:
        desc_toggle = find_first_visible(
            driver,
            [(By.XPATH, "//*[contains(text(),'Deskripsi Penelusuran') or contains(text(),'Search Description')]")],
            timeout=4,
        )
        if desc_toggle is not None:
            try:
                safe_click(driver, desc_toggle)
                time.sleep(0.5)
                desc_box = find_first_visible(
                    driver,
                    [(By.XPATH, "//textarea[contains(@aria-label,'Deskripsi') or contains(@aria-label,'Search')]")],
                    timeout=4,
                )
                if desc_box is not None:
                    safe_click(driver, desc_box)
                    desc_box.send_keys(Keys.CONTROL + "a")
                    desc_box.send_keys(meta_desc[:150])
            except Exception:
                pass


def publish_or_save_post(driver: webdriver.Chrome, publish: bool = True) -> None:
    if publish:
        pub_btn = find_first_visible(
            driver,
            [
                (By.XPATH, "//span[normalize-space()='Publikasikan' or normalize-space()='Publish']/ancestor::div[@role='button'][1]"),
                (By.XPATH, "//div[@role='button' and (@aria-label='Publikasikan' or @aria-label='Publish')]"),
            ],
            timeout=12,
        )
        if pub_btn is None:
            raise RuntimeError("Tombol 'Publikasikan / Publish' tidak ditemukan.")
        safe_click(driver, pub_btn)
        time.sleep(1.2)

        # Klik Konfirmasi pada popup konfirmasi publikasi
        confirm_btn = find_first_visible(
            driver,
            [
                (By.XPATH, "//span[normalize-space()='Konfirmasi' or normalize-space()='Confirm']/ancestor::div[@role='button'][1]"),
                (By.XPATH, "//button[normalize-space()='Konfirmasi' or normalize-space()='Confirm']"),
            ],
            timeout=10,
        )
        if confirm_btn is not None:
            safe_click(driver, confirm_btn)
        time.sleep(4.0)
    else:
        # Simpan draft (Ctrl+S)
        driver.find_element(By.TAG_NAME, "body").send_keys(Keys.CONTROL + "s")
        time.sleep(3.0)


def update_manifest_from_posted_log(log_data: dict) -> None:
    names: set[str] = set()
    for entry in log_data.get("posted", []):
        for key in ("original_images", "source_images", "moved_images"):
            for v in entry.get(key) or []:
                n = Path(str(v)).name.strip().lower()
                if n:
                    names.add(n)
    MANIFEST_FILE.write_text(
        json.dumps(
            {
                "updated_at": datetime.datetime.now().isoformat(timespec="seconds"),
                "posted_images": sorted(names),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def main() -> None:
    fab.load_dotenv()
    parser = argparse.ArgumentParser(
        description="Blogger Selenium Auto Image Upload + Full SEO Publisher (Mulyoharjo Furniture)"
    )
    parser.add_argument("--plan", default="products_plan_ai.json", help="File JSON hasil AI")
    parser.add_argument("--image", default="", help="Opsional: nama file/slug spesifik di images/ untuk langsung diupload")
    parser.add_argument("--profile", default="mulyoharjo", help="Profil penjual (default: mulyoharjo)")
    parser.add_argument("--blog-id", default="", help="Override BLOG_ID")
    parser.add_argument("--chrome-user-data", default=DEFAULT_USER_DATA_DIR, help="Path User Data Chrome")
    parser.add_argument("--chrome-profile", default="Default", help="Nama profil di dalam chrome_bot_profile (default: Default)")
    parser.add_argument("--debugger-address", default="", help="Opsional: attach Chrome aktif, mis. 127.0.0.1:9222")
    parser.add_argument("--images-dir", default=str(fab.DEFAULT_IMAGES_DIR), help="Folder gambar sumber")
    parser.add_argument("--posted-images-dir", default=str(fab.DEFAULT_POSTED_IMAGES_DIR), help="Folder arsip foto tayang")
    parser.add_argument("--limit", type=int, default=1, help="Jumlah artikel per eksekusi (default: 1)")
    parser.add_argument("--draft-only", action="store_true", help="Simpan sebagai Draft (tanpa flag = langsung Publish)")
    parser.add_argument("--headless", action="store_true", help="Jalankan Chrome tanpa jendela")
    args = parser.parse_args()

    blog_id = fab.sanitize_env_value(args.blog_id or os.getenv("BLOG_ID") or "")
    if not blog_id:
        raise ValueError("BLOG_ID belum diatur di .env atau --blog-id")

    plan_path = Path(args.plan)
    if not plan_path.is_absolute():
        plan_path = BASE_DIR / plan_path
    if not plan_path.exists():
        raise FileNotFoundError(f"File plan tidak ditemukan: {plan_path}")

    raw_plan = json.loads(plan_path.read_text(encoding="utf-8"))
    items = raw_plan.get("items", raw_plan) if isinstance(raw_plan, dict) else raw_plan
    if not isinstance(items, list) or not items:
        print("[INFO] Tidak ada item di plan JSON.")
        return

    seller = fab.load_seller_profile(args.profile)
    url_map = fab.load_url_map()
    log_data = fab.load_posted_log()
    done_image_names = fab.extract_used_image_names(log_data)
    images_dir = Path(args.images_dir)
    posted_images_dir = Path(args.posted_images_dir)
    drafts_dir = fab.DEFAULT_DRAFTS_DIR
    drafts_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(random.SystemRandom().getrandbits(64))

    def find_matching_local_file(item_dict: dict) -> Path | None:
        img_list = item_dict.get("image_files") or []
        candidates: list[str] = []
        if img_list:
            candidates.append(str(img_list[0]).strip())
        slug_val = fab.slugify(fab.clean(item_dict.get("seo_slug")) or fab.clean(item_dict.get("title")), limit=60)
        if slug_val:
            for ext in (".webp", ".jpg", ".jpeg", ".png", ".gif"):
                candidates.append(f"{slug_val}{ext}")
        for cand in candidates:
            fp = images_dir / cand
            if fp.exists() and fp.is_file():
                return fp
        return None

    queue: list[tuple[dict, Path]] = []
    if args.image.strip():
        target_raw = args.image.strip()
        target_path = Path(target_raw)
        if not target_path.exists():
            target_path = images_dir / target_raw
        if not target_path.exists():
            for ext in (".webp", ".jpg", ".jpeg", ".png", ".gif"):
                cand = images_dir / f"{target_raw}{ext}"
                if cand.exists():
                    target_path = cand
                    break
        if not target_path.exists():
            raise FileNotFoundError(f"File gambar '{target_raw}' tidak ditemukan di {images_dir}.")

        matched_item = None
        t_stem = target_path.stem.lower()
        t_name = target_path.name.lower()
        for it in items:
            it_slug = fab.slugify(fab.clean(it.get("seo_slug")) or fab.clean(it.get("title")), limit=60)
            it_files = [str(x).strip().lower() for x in (it.get("image_files") or [])]
            if t_name in it_files or t_stem == it_slug or t_stem in it_slug:
                matched_item = dict(it)
                break
        if matched_item is None:
            readable_title = target_path.stem.replace("-", " ").replace("_", " ").strip().title()
            matched_item = {
                "title": readable_title,
                "seo_slug": target_path.stem,
                "image_files": [target_path.name],
            }
        queue.append((matched_item, target_path))
    else:
        # Pilih item yang fotonya ada di folder images/ (baik nama asli maupun yang sudah di-rename SEO)
        for item in items:
            img_path = find_matching_local_file(item)
            if img_path is None:
                continue
            orig_names = [str(x).strip().lower() for x in (item.get("image_files") or [])]
            if img_path.name.lower() in done_image_names or any(n in done_image_names for n in orig_names):
                continue
            queue.append((dict(item), img_path))
            if len(queue) >= max(1, args.limit):
                break

    if not queue:
        print("[SELESAI] Tidak ada foto baru yang siap diposting (semua sudah tayang atau belum ada di images/).")
        return

    print(f"[SELENIUM] Membuka Google Chrome ({args.chrome_profile}) untuk memproses {len(queue)} artikel...")
    driver = build_chrome_driver(
        user_data_dir=args.chrome_user_data,
        profile_dir=args.chrome_profile,
        debugger_address=args.debugger_address,
        headless=args.headless,
    )

    try:
        for idx, (item, orig_img_path) in enumerate(queue, start=1):
            title = fab.clean(item.get("title"))
            orig_name = orig_img_path.name
            seo_slug = fab.slugify(fab.clean(item.get("seo_slug")) or re.sub(r"^jual\s+", "", title, flags=re.I), limit=60)
            renamed_path = fab.rename_image_for_seo(orig_img_path, seo_slug=seo_slug, index=0)

            print(f"\n[{idx}/{len(queue)}] Memproses: {title} ({renamed_path.name})")
            click_new_post(driver, blog_id)
            upload_image_in_blogger_editor(driver, renamed_path)
            image_urls, _ = switch_to_html_view_and_extract_urls(driver)
            print(f"      [URL BLOGGER OK] {image_urls[0]}")

            used_skus_set = {fab.clean(e.get("sku")).upper() for e in log_data.get("posted", []) if fab.clean(e.get("sku"))}
            cur_sku = fab.clean(item.get("sku"))
            if not cur_sku or cur_sku.upper() in used_skus_set or cur_sku.isdigit():
                item["sku"] = fab.generate_unique_random_sku(used_skus_set, prefix=fab.clean(seller.get("sku_brand")) or "MLY")
            html_str, html_warns, meta_bundle = fab.build_product_html(item, seller, image_urls, rng)
            meta_bundle["warnings"] = html_warns
            html_path, json_path = fab.save_draft_files(drafts_dir, html_str, meta_bundle)

            set_html_content_in_editor(driver, html_str)
            fill_title_and_labels(
                driver,
                title=meta_bundle["title"],
                labels=meta_bundle["labels"],
                meta_desc=meta_bundle["meta_description"],
            )
            publish_or_save_post(driver, publish=not args.draft_only)

            # Simpan map, log, dan pindahkan file gambar
            url_map[renamed_path.name] = image_urls[0]
            fab.save_url_map(url_map)
            moved_paths = fab.move_posted_images([renamed_path], posted_images_dir)

            record = {
                "title": meta_bundle["title"],
                "sku": meta_bundle["sku"],
                "slug": meta_bundle["slug"],
                "labels": meta_bundle["labels"],
                "original_images": [orig_name],
                "source_images": [renamed_path.name],
                "moved_images": moved_paths,
                "images": image_urls,
                "html_file": str(html_path),
                "is_draft": bool(args.draft_only),
                "method": "selenium_chrome_profile28",
                "posted_at": datetime.datetime.now().isoformat(timespec="seconds"),
            }
            log_data["posted"].append(record)
            fab.save_posted_log(log_data)
            update_manifest_from_posted_log(log_data)
            fab.append_text_log(
                f"SELENIUM_{'DRAFT' if args.draft_only else 'PUBLISHED'} | "
                f"Title={meta_bundle['title']} | SKU={meta_bundle['sku']} | Labels={','.join(meta_bundle['labels'])}"
            )
            print(f"      [BERHASIL] '{meta_bundle['title']}' selesai ({'Draft' if args.draft_only else 'Published'})!")
    finally:
        driver.quit()


if __name__ == "__main__":
    main()