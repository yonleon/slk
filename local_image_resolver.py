# -*- coding: utf-8 -*-
"""
LOCAL IMAGE RESOLVER (D:\blogger\images -> URL Publik untuk HTML & Schema Blogger)
Karena Blogger Data API v3 tidak memiliki endpoint upload biner gambar langsung,
modul ini mengambil gambar dari D:\blogger\images (atau subfolder per SKU/produk),
menyalin ke folder staging lokal (opsional resize/optimasi), lalu mengubahnya menjadi
URL publik berdasarkan:
1) mapping URL di image_urls_map.json (berdasarkan nama file / SKU / urutan), atau
2) base_public_url (mis. https://cdn.domainanda.com/images/<nama_file>), atau
3) endpoint upload HTTP kustom yang mengembalikan {"url": "https://..."}.
"""

import json
from pathlib import Path
import shutil
import urllib.parse
import requests

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}


def find_images_for_item(item: dict, images_dir: Path) -> list[Path]:
    if not images_dir.exists():
        return []

    all_files = [
        p for p in sorted(images_dir.rglob("*"))
        if p.is_file() and p.suffix.lower() in IMAGE_EXTS
    ]
    if not all_files:
        return []

    # Jika di item sudah disebut nama file spesifik (mis. "images_files": ["pintu-1.jpg", "pintu-2.jpg"])
    explicit_names = item.get("image_files") or item.get("files")
    if isinstance(explicit_names, list) and explicit_names:
        wanted = {str(x).strip().lower(): idx for idx, x in enumerate(explicit_names)}
        matched = [p for p in all_files if p.name.lower() in wanted]
        if matched:
            matched.sort(key=lambda p: wanted.get(p.name.lower(), 9999))
            return matched

    # Cocokkan berdasarkan SKU, base_title, subject, atau title
    keys = []
    for k in (item.get("sku"), item.get("base_title"), item.get("subject"), item.get("title")):
        s = str(k or "").strip().lower()
        if s:
            keys.append(s)
            first_tok = s.split()[0]
            if len(first_tok) >= 3:
                keys.append(first_tok)

    matched = []
    for p in all_files:
        stem_lower = p.stem.lower()
        rel_lower = str(p.relative_to(images_dir)).lower()
        if any(k in stem_lower or k in rel_lower for k in keys if k):
            matched.append(p)

    return matched


def upload_file_to_endpoint(file_path: Path, endpoint: str, field_name: str = "file", extra_headers: dict | None = None) -> str:
    headers = dict(extra_headers or {})
    with file_path.open("rb") as fh:
        resp = requests.post(
            endpoint,
            files={field_name: (file_path.name, fh)},
            headers=headers,
            timeout=30,
        )
    resp.raise_for_status()
    data = resp.json()
    url = (data.get("url") or data.get("data", {}).get("url") if isinstance(data.get("data"), dict) else data.get("url") or "").strip()
    if not url.startswith(("http://", "https://")):
        raise ValueError(f"Respons upload tidak mengembalikan URL valid untuk {file_path.name}: {data}")
    return url


def resolve_item_images(
    item: dict,
    images_dir: Path,
    staged_dir: Path,
    url_map: dict | None = None,
    public_base_url: str = "",
    upload_endpoint: str = "",
    upload_field: str = "file",
    upload_headers: dict | None = None,
) -> tuple[list[str], list[str]]:
    """
    Kembalikan (list_url_publik, list_peringatan).
    Jika field `images` di item sudah berisi URL http/https, tetap dipakai/digabung.
    """
    warnings: list[str] = []
    resolved_urls: list[str] = []
    seen: set[str] = set()

    def add_url(u: str) -> None:
        u = (u or "").strip()
        if u and u not in seen:
            seen.add(u)
            resolved_urls.append(u)

    # 1. URL yang sudah ada di field `images`
    existing_raw = str(item.get("images") or "").strip()
    for tok in existing_raw.replace(",", "\n").splitlines():
        tok = tok.strip()
        if tok.startswith(("http://", "https://")):
            add_url(tok)

    # 2. Cari file gambar lokal di D:\blogger\images
    local_files = find_images_for_item(item, images_dir)
    staged_dir.mkdir(parents=True, exist_ok=True)

    url_map = url_map or {}
    sku = str(item.get("sku") or "").strip()
    base_clean = public_base_url.strip().rstrip("/")

    for idx, src_file in enumerate(local_files, start=1):
        staged_file = staged_dir / src_file.name
        if not staged_file.exists() or staged_file.stat().st_mtime != src_file.stat().st_mtime:
            shutil.copy2(src_file, staged_file)

        # Cek mapping berdasarkan nama file, SKU+index, atau SKU
        mapped_url = ""
        if src_file.name in url_map:
            mapped_url = str(url_map[src_file.name])
        elif src_file.name.lower() in url_map:
            mapped_url = str(url_map[src_file.name.lower()])
        elif sku and f"{sku}:{idx}" in url_map:
            mapped_url = str(url_map[f"{sku}:{idx}"])
        elif sku and sku in url_map:
            val = url_map[sku]
            if isinstance(val, list) and len(val) >= idx:
                mapped_url = str(val[idx - 1])
            elif isinstance(val, str):
                mapped_url = val

        if mapped_url.startswith(("http://", "https://")):
            add_url(mapped_url)
            continue

        if upload_endpoint:
            try:
                up_url = upload_file_to_endpoint(
                    staged_file,
                    upload_endpoint,
                    field_name=upload_field,
                    extra_headers=upload_headers,
                )
                add_url(up_url)
                continue
            except Exception as exc:
                warnings.append(f"gagal upload {src_file.name}: {exc}")

        if base_clean:
            encoded_name = urllib.parse.quote(src_file.name)
            add_url(f"{base_clean}/{encoded_name}")
        else:
            warnings.append(
                f"file lokal '{src_file.name}' belum punya URL publik (isi image_urls_map.json, public_base_url, atau upload_endpoint)"
            )

    if not local_files and not resolved_urls:
        warnings.append(f"tidak ada gambar ditemukan di {images_dir} untuk produk '{item.get('sku') or item.get('base_title') or item.get('title')}'")

    return resolved_urls, warnings
