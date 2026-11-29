# -*- coding: utf-8 -*-
"""
AUTO BLOGGER VIA POST-BY-EMAIL DRAFT + BLOGGER API v3
Alur:
1. Kirim 1 file gambar lokal ke alamat Post-by-Email Blogger via SMTP Gmail (App Password)
   dengan opsi "Simpan email sebagai draf entri" aktif di Blogger.
2. Tunggu 15 detik agar draf diproses server Blogger, lalu cari draf terbaru berdasarkan
   subject unik menggunakan Blogger API v3 (dengan auto-refresh OAuth2 token).
3. Ekstrak URL gambar resmi server Blogger (googleusercontent.com) dari HTML draf
   menggunakan BeautifulSoup.
4. Perbarui (PUT) draf tersebut dengan judul artikel baru, label, dan struktur HTML rapi
   yang memakai URL gambar hasil ekstraksi.
5. Publikasikan (POST /publish) draf tersebut agar langsung tayang.
"""

import argparse
import datetime
import email.utils
from email.message import EmailMessage
import json
import os
from pathlib import Path
import re
import smtplib
import time
import uuid

from bs4 import BeautifulSoup
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

BASE_DIR = Path(__file__).resolve().parent
CREDENTIALS_FILE = BASE_DIR / "credentials.json"
TOKEN_FILE = BASE_DIR / "token.json"
LOG_FILE = BASE_DIR / "posted_log.json"
SCOPES = ["https://www.googleapis.com/auth/blogger"]

MIME_BY_EXT = {
    ".jpg": ("image", "jpeg"),
    ".jpeg": ("image", "jpeg"),
    ".png": ("image", "png"),
    ".webp": ("image", "webp"),
    ".gif": ("image", "gif"),
}


def load_dotenv() -> None:
    """Memuat variabel lingkungan dari .env atau .env.txt jika tersedia."""
    for env_path in (BASE_DIR / ".env", BASE_DIR / ".env.txt"):
        if env_path.exists():
            for raw_line in env_path.read_text(encoding="utf-8-sig").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, val = line.split("=", 1)
                os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))
            break


def get_blogger_service():
    """
    Membuat service Blogger API v3 dengan auto-refresh token OAuth2.
    Jika token kedaluwarsa dan memiliki refresh_token, akan di-refresh otomatis.
    """
    if not CREDENTIALS_FILE.exists():
        raise FileNotFoundError(f"File OAuth client tidak ditemukan: {CREDENTIALS_FILE}")

    creds = None
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_FILE), SCOPES)
            creds = flow.run_local_server(port=0)
        TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")

    return build("blogger", "v3", credentials=creds)


def send_image_to_blogger_email(
    smtp_sender: str,
    app_password: str,
    blogger_post_email: str,
    image_path: Path,
    unique_subject: str,
) -> None:
    """
    Langkah 1: Mengirim 1 file gambar lokal ke alamat Post-by-Email Blogger
    menggunakan SMTP Gmail + App Password.
    """
    if not image_path.exists() or not image_path.is_file():
        raise FileNotFoundError(f"File gambar tidak ditemukan: {image_path}")

    ext = image_path.suffix.lower()
    if ext not in MIME_BY_EXT:
        raise ValueError(f"Format gambar '{ext}' tidak didukung. Gunakan: {', '.join(MIME_BY_EXT.keys())}")

    maintype, subtype = MIME_BY_EXT[ext]
    msg = EmailMessage()
    msg["From"] = smtp_sender
    msg["To"] = blogger_post_email
    msg["Subject"] = unique_subject
    msg["Date"] = email.utils.formatdate(localtime=True)
    msg.set_content(f"Unggah aset gambar otomatis untuk artikel: {unique_subject}")

    img_bytes = image_path.read_bytes()
    msg.add_attachment(
        img_bytes,
        maintype=maintype,
        subtype=subtype,
        filename=image_path.name,
    )

    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as server:
        server.login(smtp_sender, app_password)
        server.send_message(msg)


def find_draft_by_subject(service, blog_id: str, unique_subject: str, retries: int = 4, delay: float = 5.0) -> dict:
    """
    Langkah 2: Mengambil draf terbaru dari Blogger API v3 berdasarkan subject email yang unik.
    Melakukan percobaan ulang singkat jika server Blogger masih memproses email masuk.
    """
    for attempt in range(1, retries + 1):
        resp = service.posts().list(
            blogId=blog_id,
            status="DRAFT",
            fetchBodies=True,
            maxResults=25,
        ).execute()
        items = resp.get("items", [])

        # Urutkan terbaru terlebih dahulu berdasarkan tanggal pembaruan/pembuatan
        items.sort(key=lambda x: x.get("updated") or x.get("published") or "", reverse=True)

        for post in items:
            if (post.get("title") or "").strip() == unique_subject.strip():
                return post

        if attempt < retries:
            time.sleep(delay)

    raise TimeoutError(f"Draf dengan subject '{unique_subject}' belum ditemukan di Blogger setelah {retries} percobaan.")


def extract_blogger_image_urls(html_content: str) -> list[str]:
    """
    Langkah 3: Mengekstrak URL gambar resmi server Blogger (googleusercontent.com)
    dari konten HTML draf menggunakan BeautifulSoup.
    """
    soup = BeautifulSoup(html_content or "", "html.parser")
    urls: list[str] = []
    seen: set[str] = set()

    for img in soup.find_all("img"):
        src = (img.get("src") or "").strip()
        if not src:
            continue
        if "googleusercontent.com" in src and src not in seen:
            seen.add(src)
            urls.append(src)

    # Cadangan jika URL berada di atribut href tautan gambar
    if not urls:
        for a in soup.find_all("a"):
            href = (a.get("href") or "").strip()
            if "googleusercontent.com" in href and href not in seen:
                seen.add(href)
                urls.append(href)

    if not urls:
        raise ValueError("Tidak ditemukan URL gambar googleusercontent.com di dalam konten HTML draf.")

    return urls


def build_clean_article_html(
    title: str,
    sku: str,
    material: str,
    dimension: str,
    finishing: str,
    color: str,
    price_text: str,
    company: str,
    whatsapp: str,
    image_urls: list[str],
) -> str:
    """
    Menyusun struktur HTML artikel produk yang rapi lengkap dengan atribut alt & title
    pada gambar serta Schema.org Product.
    """
    wa_digits = re.sub(r"\D", "", whatsapp or "")
    if wa_digits.startswith("0"):
        wa_digits = "62" + wa_digits[1:]
    elif wa_digits.startswith("8"):
        wa_digits = "62" + wa_digits

    gallery_html_parts = []
    for idx, url in enumerate(image_urls, start=1):
        alt_text = f"{title} - {material} - tampak {idx}".strip(" -")
        title_text = f"{title} ({idx})"
        gallery_html_parts.append(
            f'<div style="text-align:center;margin:16px 0;">'
            f'<a href="{url}" title="{title_text}" target="_blank" rel="noopener">'
            f'<img src="{url}" alt="{alt_text}" title="{title_text}" '
            f'style="max-width:100%;height:auto;border-radius:6px;" />'
            f"</a></div>"
        )

    spec_rows = []
    for label, val in [
        ("Produsen", company),
        ("Kode SKU", sku),
        ("Material", material),
        ("Ukuran / Dimensi", dimension),
        ("Finishing", finishing),
        ("Warna", color),
        ("Harga", price_text),
    ]:
        if val:
            spec_rows.append(
                f'<tr><td style="padding:8px 12px;border:1px solid #ddd;font-weight:600;width:35%;">{label}</td>'
                f'<td style="padding:8px 12px;border:1px solid #ddd;">{val}</td></tr>'
            )

    spec_table = ""
    if spec_rows:
        spec_table = (
            '<h3 style="margin:24px 0 10px;">Spesifikasi Produk</h3>'
            '<table style="width:100%;border-collapse:collapse;margin-bottom:18px;">'
            f"<tbody>{''.join(spec_rows)}</tbody></table>"
        )

    cta_html = ""
    if wa_digits:
        cta_html = (
            '<h3 style="margin:24px 0 10px;">Informasi &amp; Pemesanan</h3>'
            f'<p>Hubungi <strong>{company}</strong> untuk menanyakan detail spesifikasi, estimasi pengerjaan, dan pemesanan:</p>'
            f'<p><a href="https://wa.me/{wa_digits}" target="_blank" rel="noopener" '
            'style="display:inline-block;padding:10px 18px;background:#25D366;color:#fff;'
            'text-decoration:none;border-radius:6px;font-weight:600;">'
            f"Chat WhatsApp {whatsapp}</a></p>"
        )

    html = (
        '<div itemscope itemtype="https://schema.org/Product" style="line-height:1.75;">'
        f'<meta itemprop="name" content="{title}" />'
        f'<h2 style="margin:0 0 12px;">{title}</h2>'
        f'<p itemprop="description">{title} diproduksi oleh {company} dengan perhatian pada kerapian detail dan kualitas material.</p>'
        f"{''.join(gallery_html_parts)}"
        f"{spec_table}"
        f"{cta_html}"
        "</div>"
    )
    return html


def update_and_publish_draft(
    service,
    blog_id: str,
    draft_post: dict,
    new_title: str,
    labels: list[str],
    updated_html: str,
) -> dict:
    """
    Langkah 4 & 5:
    - Memperbarui (PUT / posts.update) draf dengan judul baru, label, dan HTML baru.
    - Mempublikasikan (POST / posts.publish) draf agar langsung tayang.
    """
    post_id = draft_post["id"]
    body = {
        "kind": "blogger#post",
        "id": post_id,
        "blog": {"id": blog_id},
        "title": new_title,
        "content": updated_html,
        "labels": labels,
    }

    # Perbarui konten draf terlebih dahulu (PUT)
    service.posts().update(
        blogId=blog_id,
        postId=post_id,
        body=body,
        revert=False,
    ).execute()

    # Publikasikan draf agar langsung tayang (POST /publish)
    published_post = service.posts().publish(
        blogId=blog_id,
        postId=post_id,
    ).execute()

    return published_post


def append_posted_log(record: dict) -> None:
    """Mencatat riwayat postingan yang berhasil dipublikasikan ke posted_log.json."""
    log_data = {"posted": []}
    if LOG_FILE.exists():
        try:
            loaded = json.loads(LOG_FILE.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and isinstance(loaded.get("posted"), list):
                log_data = loaded
        except Exception:
            pass
    log_data["posted"].append(record)
    LOG_FILE.write_text(json.dumps(log_data, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(
        description="Kirim gambar via Post-by-Email draft -> ekstrak URL Blogger -> update & publish artikel"
    )
    parser.add_argument("--image", required=True, help="Path file gambar lokal, mis. D:\\blogger\\images\\pintu (1).webp")
    parser.add_argument("--title", required=True, help="Judul akhir artikel di Blogger")
    parser.add_argument("--labels", default="Pintu,Kayu Jati,Jepara,Furniture", help="Label dipisah koma")
    parser.add_argument("--sku", default="", help="Kode SKU produk")
    parser.add_argument("--material", default="Kayu Jati", help="Bahan material produk")
    parser.add_argument("--dimension", default="", help="Ukuran / dimensi produk")
    parser.add_argument("--finishing", default="", help="Jenis finishing")
    parser.add_argument("--color", default="", help="Warna produk")
    parser.add_argument("--price", default="", help="Teks harga, mis. Rp 4.500.000,-")
    parser.add_argument("--company", default="Mulyoharjo Furniture", help="Nama produsen/toko")
    parser.add_argument("--whatsapp", default="0822-4545-5788", help="Nomor WhatsApp")
    parser.add_argument("--blog-id", default="", help="Override BLOG_ID")
    parser.add_argument("--post-email", default="", help="Override BLOGGER_POST_EMAIL")
    parser.add_argument("--smtp-sender", default="", help="Override GMAIL_SENDER")
    parser.add_argument("--app-password", default="", help="Override GMAIL_APP_PASSWORD")
    parser.add_argument("--wait-seconds", type=int, default=15, help="Waktu tunggu sebelum mengambil draf (default: 15)")
    args = parser.parse_args()

    blog_id = (args.blog_id or os.getenv("BLOG_ID") or "").strip()
    post_email = (args.post_email or os.getenv("BLOGGER_POST_EMAIL") or "").strip()
    smtp_sender = (args.smtp_sender or os.getenv("GMAIL_SENDER") or "").strip()
    app_password = (args.app_password or os.getenv("GMAIL_APP_PASSWORD") or "").strip()

    if not blog_id:
        raise ValueError("BLOG_ID belum diatur di argumen --blog-id atau file .env")
    if not post_email:
        raise ValueError("Alamat Post-by-Email belum diatur di --post-email atau BLOGGER_POST_EMAIL di .env")
    if not smtp_sender or not app_password:
        raise ValueError("Kredensial SMTP Gmail (GMAIL_SENDER / GMAIL_APP_PASSWORD) belum lengkap")

    image_path = Path(args.image)
    unique_subject = f"AUTO-IMG-{uuid.uuid4().hex[:10]}"
    labels = [lbl.strip() for lbl in args.labels.split(",") if lbl.strip()]

    try:
        # 1. Kirim gambar ke alamat Post-by-Email Blogger agar masuk sebagai draf
        print(f"[1/5] Mengirim '{image_path.name}' ke {post_email} (subject: {unique_subject})...")
        send_image_to_blogger_email(
            smtp_sender=smtp_sender,
            app_password=app_password,
            blogger_post_email=post_email,
            image_path=image_path,
            unique_subject=unique_subject,
        )

        # 2. Tunggu 15 detik lalu ambil draf terbaru berdasarkan subject unik
        print(f"[2/5] Menunggu {args.wait_seconds} detik agar draf tersedia di Blogger API...")
        time.sleep(max(1, args.wait_seconds))

        service = get_blogger_service()
        draft_post = find_draft_by_subject(service=service, blog_id=blog_id, unique_subject=unique_subject)
        draft_id = draft_post["id"]
        print(f"      Draf ditemukan -> ID: {draft_id}")

        # 3. Ekstrak URL gambar resmi server Blogger (googleusercontent.com)
        print("[3/5] Mengekstrak URL gambar googleusercontent.com dari HTML draf...")
        image_urls = extract_blogger_image_urls(draft_post.get("content", ""))
        print(f"      URL gambar ditemukan ({len(image_urls)}): {image_urls[0]}")

        # 4. Perbarui (PUT) draf dengan judul, label, dan HTML rapi
        print(f"[4/5] Memperbarui draf dengan judul '{args.title}' dan label {labels}...")
        final_html = build_clean_article_html(
            title=args.title,
            sku=args.sku,
            material=args.material,
            dimension=args.dimension,
            finishing=args.finishing,
            color=args.color,
            price_text=args.price,
            company=args.company,
            whatsapp=args.whatsapp,
            image_urls=image_urls,
        )

        # 5. Update lalu publikasikan draf agar langsung tayang
        print("[5/5] Mempublikasikan draf ke Blogger...")
        published = update_and_publish_draft(
            service=service,
            blog_id=blog_id,
            draft_post=draft_post,
            new_title=args.title,
            labels=labels,
            updated_html=final_html,
        )

        post_url = published.get("url", "")
        print(f"BERHASIL TAYANG! ID: {published.get('id')} | URL: {post_url}")

        append_posted_log(
            {
                "title": args.title,
                "sku": args.sku,
                "post_id": published.get("id"),
                "url": post_url,
                "labels": labels,
                "images": image_urls,
                "posted_at": datetime.datetime.now().isoformat(timespec="seconds"),
            }
        )

    except HttpError as http_err:
        print(f"[ERROR BLOGGER API] Status {http_err.resp.status}: {http_err._get_reason()}")
        raise
    except smtplib.SMTPException as smtp_err:
        print(f"[ERROR SMTP GMAIL] Gagal mengirim email: {smtp_err}")
        raise
    except Exception as exc:
        print(f"[ERROR] {exc}")
        raise


if __name__ == "__main__":
    main()