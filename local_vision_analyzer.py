# -*- coding: utf-8 -*-
"""
LOCAL VISION ANALYZER v3.1 — MULYOHARJO FURNITURE (Gemma 3 4B + Full SEO Alt/Title/Slug + Label Nama Barang)
Pembaruan v3.1:
- Menghasilkan langsung `seo_alt`, `seo_title`, dan `seo_slug` yang mengalir natural dan spesifik ke produk.
- `labels` ketat hanya berisi NAMA BARANG SAJA (Pintu, Lemari, Meja Makan, Meja Tamu, Kursi Tamu, Sofa, dll.).
- Akurasi visual Kayu Suar (Trembesi), Kayu Jati, Kayu Mahoni, finishing, warna, dan gaya desain.
"""

import argparse
import base64
import csv
import io
import json
import os
from pathlib import Path
import re
import secrets
import sys
import time
import urllib.error
import urllib.request

try:
    from PIL import Image
except ImportError:
    Image = None

BASE_DIR = Path(__file__).resolve().parent
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
DEFAULT_OLLAMA_HOST = "http://localhost:11434"
DEFAULT_OLLAMA_MODEL = "gemma3:4b"
DEFAULT_CACHE_FILE = BASE_DIR / "ai_vision_cache.json"
DEFAULT_MANIFEST_FILE = BASE_DIR / "posted_manifest.json"
DEFAULT_SKU_REGISTRY_FILE = BASE_DIR / "sku_registry.json"

PRODUCT_ITEM_LABEL_RULES = [
    (r"\bmeja\s+makan\b|\bdining\s+table\b", "Meja Makan"),
    (r"\bmeja\s+tamu\b|\bmeja\s+kopi\b|\bcoffee\s+table\b", "Meja Tamu"),
    (r"\bmeja\s+kerja\b|\bmeja\s+belajar\b|\bdesk\b", "Meja Kerja"),
    (r"\bmeja\s+konsol\b|\bconsole\s+table\b", "Meja Konsol"),
    (r"\bmeja\s+rias\b|\btolet\b", "Meja Rias"),
    (r"\bmeja\s+tv\b", "Meja TV"),
    (r"\bmeja\s+bar\b", "Meja Bar"),
    (r"\bmeja\b|\btable\b|\bslab\b", "Meja"),
    (r"\bkursi\s+tamu\b", "Kursi Tamu"),
    (r"\bkursi\s+makan\b", "Kursi Makan"),
    (r"\bkursi\s+santai\b|\bkursi\s+malas\b", "Kursi Santai"),
    (r"\bkursi\s+teras\b", "Kursi Teras"),
    (r"\bkursi\s+bar\b", "Kursi Bar"),
    (r"\bkursi\b|\bchair\b|\barmchair\b", "Kursi"),
    (r"\bsofa\b", "Sofa"),
    (r"\bbangku\b|\bbench\b", "Bangku"),
    (r"\bgebyok\b", "Gebyok"),
    (r"\bpintu\b|\bdaun\s+pintu\b|\bdoor\b", "Pintu"),
    (r"\blemari\s+pakaian\b|\bwardrobe\b", "Lemari Pakaian"),
    (r"\blemari\s+hias\b|\blemari\s+pajangan\b", "Lemari Hias"),
    (r"\blemari\b|\balmari\b|\bcabinet\b", "Lemari"),
    (r"\bbufet\b|\bbuffet\b|\bsideboard\b", "Bufet"),
    (r"\btempat\s+tidur\b|\bdipan\b|\bbed\b", "Tempat Tidur"),
    (r"\bnakas\b|\bnightstand\b", "Nakas"),
    (r"\bwall\s*panel\b|\bpanel\s+dinding\b", "Wall Panel"),
    (r"\brak\s+buku\b|\bbookshelf\b", "Rak Buku"),
    (r"\brak\b|\bshelf\b", "Rak"),
    (r"\bcermin\b|\bmirror\b", "Cermin"),
    (r"\bkaligrafi\b", "Kaligrafi"),
    (r"\bmimbar\b", "Mimbar"),
    (r"\bgazebo\b", "Gazebo"),
    (r"\bpartisi\b", "Partisi"),
]

SYSTEM_PROMPT = """Kamu ahli katalog SEO Mulyoharjo Furniture Jepara. Analisis foto produk secara teliti lalu balas HANYA 1 objek JSON valid (bahasa Indonesia natural, mengalir, ramah SEO, tanpa teks lain).

Panduan identifikasi visual wajib:
- Material kayu WAJIB mengikuti aturan visual ini:
  * "Kayu Suar (Trembesi)": KHUSUS untuk meja papan utuh (solid slab) berukuran JUMBO, besar, dan sangat tebal (umumnya live edge / papan lebar masif). JANGAN PERNAH memakai Kayu Suar untuk desain klasik, pintu, lemari, atau ukiran!
  * Jika desainnya KLASIK atau UKIR (pintu klasik, lemari klasik, kursi/sofa klasik, bufet klasik, tempat tidur klasik, wall panel): WAJIB pilih "Kayu Jati" (bila serat kayu natural/cokelat madu/salak/tua terlihat) atau "Kayu Mahoni" (bila memakai cat duco putih/krem/hitam/abu-abu/emas/gold leaf/silver atau klasik Eropa cokelat kemerahan).
  * Jika ada kombinasi (kaki besi, kain velvet/linen/kulit, marmer, kaca, rotan), tulis lengkap mis. "Kayu Suar (Trembesi) & Kaki Besi".
- Warna: warna dominan + aksen secara akurat.
- Finishing: mis. "Natural Doff", "Natural Glossy", "Melamine Semi-Doff", "Cat Duco", "Gold Leaf", "Rustic Alami".
- Gaya Desain: mis. "Live Edge Rustic", "Klasik Ukir Jepara", "Minimalis Modern", "American Classic", "French Classic", "Industrial", "Japandi".
- Label/Kategori: HANYA nama barang saja (mis. "Pintu", "Lemari", "Meja Makan", "Meja Tamu", "Kursi Tamu", "Sofa", "Bufet", "Tempat Tidur", "Nakas", "Wall Panel", "Gebyok", "Rak"). Jangan masukkan nama bahan, kota, atau kata "Furniture" di labels.
- Estimasi harga referensi wajar pasar furniture Jepara dalam angka bulat Rupiah tanpa titik/Rp (contoh: Nakas/Kursi "1850000", Meja Tamu/Bufet "4500000", Pintu/Meja Makan/Lemari/Sofa "7500000", Set Besar/Gebyok "18500000"). Jangan mengarang ukuran; isi "" jika tidak terlihat.

Format JSON wajib:
{
  "title": "Judul produk SEO natural 6-10 kata memuat nama barang + material + gaya/warna (tanpa kata Jual)",
  "category": "Nama barang utama saja (mis. Pintu, Lemari, Meja Makan, Kursi Tamu, Sofa, Bufet, Tempat Tidur)",
  "material": "Material akurat sesuai visual",
  "finishing": "Jenis finishing terlihat",
  "color": "Warna dominan & aksen akurat",
  "style": "Gaya desain akurat",
  "description": "Deskripsi produk 2-3 kalimat natural dan mengalir sesuai visual foto.",
  "extra": "Detail visual tambahan singkat (jumlah daun/dudukan/laci, tepi live-edge, handle, atau rekomendasi ruangan).",
  "seo_alt": "Alt text gambar natural spesifik produk 10-16 kata (nama barang, material, warna, detail utama, Mulyoharjo Furniture)",
  "seo_title": "Title gambar ringkas ramah SEO 6-10 kata (nama barang, warna/finishing, Mulyoharjo Furniture)",
  "seo_slug": "slug-url-dan-nama-file-huruf-kecil-dipisah-strip-tanpa-simbol",
  "labels": ["NamaBarangSaja"],
  "price": "Angka bulat estimasi harga Rupiah tanpa titik (mis. 6500000)",
  "sku_prefix": "KODE3HURUF"
}"""


def clean_text(val) -> str:
    return " ".join(str(val or "").split())


def slugify(text: str, limit: int = 60) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", clean_text(text).lower()).strip("-")
    if len(s) > limit:
        s = s[:limit].rsplit("-", 1)[0] or s[:limit]
    return s.strip("-")


def natural_sort_key(path: Path) -> list:
    parts = re.split(r"(\d+)", path.name.lower())
    return [int(p) if p.isdigit() else p for p in parts]


def load_json_dict(path: Path) -> dict:
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def save_json_dict(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def load_posted_manifest(manifest_path: Path = DEFAULT_MANIFEST_FILE) -> set[str]:
    data = load_json_dict(manifest_path)
    items = data.get("posted_images") or []
    return {str(x).strip().lower() for x in items if str(x).strip()}



SKU_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generate_unique_random_sku(used_skus: set[str], prefix: str = "MLY") -> str:
    """Membuat kode SKU random acak unik (mis. MLY-7K4P9X) yang dijamin tidak pernah duplikat."""
    clean_pref = re.sub(r"[^A-Za-z0-9]", "", prefix or "MLY").upper()[:4] or "MLY"
    for _ in range(1000):
        code = "".join(secrets.choice(SKU_ALPHABET) for _ in range(6))
        cand = f"{clean_pref}-{code}"
        if cand.upper() not in used_skus:
            used_skus.add(cand.upper())
            return cand
    return f"{clean_pref}-{secrets.token_hex(4).upper()}"


def get_or_assign_permanent_sku(image_name: str, registry_path: Path = DEFAULT_SKU_REGISTRY_FILE, prefix: str = "MLY") -> str:
    """
    Memberikan kode SKU RANDOM unik (anti-duplikat) per nama file gambar.
    Disimpan di sku_registry.json agar setiap produk punya SKU random berbeda dan tidak pernah duplikat.
    """
    reg = load_json_dict(registry_path)
    by_image = reg.get("by_image") if isinstance(reg.get("by_image"), dict) else {}
    used_skus = {str(x).strip().upper() for x in (reg.get("used_skus") or []) if str(x).strip()}
    for v in by_image.values():
        if str(v).strip():
            used_skus.add(str(v).strip().upper())

    key = image_name.strip().lower()
    existing = str(by_image.get(key) or "").strip()
    if existing and "-" in existing:
        return existing

    new_sku = generate_unique_random_sku(used_skus, prefix=prefix)
    by_image[key] = new_sku
    save_json_dict(registry_path, {"used_skus": sorted(used_skus), "by_image": by_image})
    return new_sku


def make_cache_key(image_path: Path, model: str) -> str:
    stat = image_path.stat()
    return f"{image_path.name}::{stat.st_size}::{model}::v3.3"


def list_candidate_images(images_dir: Path, manifest_path: Path = DEFAULT_MANIFEST_FILE) -> list[Path]:
    if not images_dir.exists():
        return []
    posted_names = load_posted_manifest(manifest_path)
    files = [
        p for p in images_dir.iterdir()
        if p.is_file() and p.suffix.lower() in IMAGE_EXTS and p.name.lower() not in posted_names
    ]
    files.sort(key=natural_sort_key)
    return files


def count_uncached_images(
    images_dir: Path,
    model: str,
    cache_path: Path = DEFAULT_CACHE_FILE,
    manifest_path: Path = DEFAULT_MANIFEST_FILE,
) -> int:
    candidates = list_candidate_images(images_dir, manifest_path=manifest_path)
    cache_data = load_json_dict(cache_path)
    return sum(1 for img in candidates if make_cache_key(img, model) not in cache_data)


def encode_image_optimized(image_path: Path, max_side: int = 336) -> str:
    if Image is not None and max_side > 0:
        try:
            with Image.open(image_path) as img:
                if img.mode != "RGB":
                    img = img.convert("RGB")
                w, h = img.size
                if max(w, h) > max_side:
                    img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=75, optimize=True)
                return base64.b64encode(buf.getvalue()).decode("ascii")
        except Exception:
            pass
    return base64.b64encode(image_path.read_bytes()).decode("ascii")


def infer_filename_hint(image_path: Path) -> str:
    stem = image_path.stem.lower()
    hints = []
    if any(k in stem for k in ("suar", "trembesi", "meh", "slab")):
        hints.append("nama file menyebut kayu suar/trembesi")
    elif any(k in stem for k in ("jati", "teak")):
        hints.append("nama file menyebut kayu jati")
    elif any(k in stem for k in ("mahoni", "mahogany")):
        hints.append("nama file menyebut kayu mahoni")
    if "duco" in stem:
        hints.append("nama file menyebut finishing duco")
    return "; ".join(hints)


def extract_item_only_labels(category: str, title: str) -> list[str]:
    matched: list[str] = []
    seen: set[str] = set()
    for src in (clean_text(category), clean_text(title)):
        if not src:
            continue
        low = src.lower()
        for pattern, lbl in PRODUCT_ITEM_LABEL_RULES:
            if re.search(pattern, low, flags=re.I):
                key = lbl.lower()
                if key in ("meja", "kursi", "lemari", "rak") and any(
                    ex.lower().startswith(key + " ") for ex in matched
                ):
                    continue
                if key not in seen:
                    seen.add(key)
                    matched.append(lbl)
        if matched:
            break
    if not matched and clean_text(category):
        cat_clean = clean_text(category).split(">")[-1].strip()
        if 1 <= len(cat_clean.split()) <= 3:
            matched.append(cat_clean.title())
    return matched[:2]


def check_ollama_ready(host: str = DEFAULT_OLLAMA_HOST, model: str = DEFAULT_OLLAMA_MODEL, timeout: int = 10) -> tuple[bool, str]:
    base = host.rstrip("/")
    req = urllib.request.Request(f"{base}/api/tags", method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        return False, f"Server Ollama tidak dapat diakses di {base} ({exc})."
    except Exception as exc:
        return False, f"Gagal membaca status Ollama di {base}: {exc}"

    models = [m.get("name", "") for m in payload.get("models", []) if isinstance(m, dict)]
    target = model.strip()
    if any(m == target or m.startswith(f"{target}:") for m in models):
        return True, f"Ollama aktif di {base} dengan model '{target}'."

    available = ", ".join(models[:10]) if models else "(belum ada model)"
    return False, f"Model '{target}' belum tersedia di {base}. Tersedia: {available}."


def _sanitize_json_text(raw: str) -> str:
    """Membersihkan tanda kutip melengkung (“ ” ‘ ’) dan koma menggantung dari output AI."""
    t = (raw or "").strip()
    t = re.sub(r"<think>.*?</think>", "", t, flags=re.S | re.I).strip()
    t = t.replace("\u201c", '"').replace("\u201d", '"').replace("\u2018", "'").replace("\u2019", "'")
    return t


def _regex_fallback_extract(text: str) -> dict:
    """Cadangan ekstraksi field satu per satu jika JSON sedikit cacat (mis. kutip ganda tak ter-escape)."""
    result: dict = {}
    keys = (
        "title", "category", "material", "finishing", "color", "style",
        "description", "extra", "seo_alt", "seo_title", "seo_slug", "price", "sku_prefix",
    )
    for k in keys:
        m = re.search(rf'"{k}"\s*:\s*"([^"\r\n]+)"', text)
        if m:
            result[k] = m.group(1).strip()
    m_lbl = re.search(r'"labels"\s*:\s*\[(.*?)\]', text, flags=re.S)
    if m_lbl:
        result["labels"] = re.findall(r'"([^"]+)"', m_lbl.group(1))
    return result


def extract_json_object(raw_text: str) -> dict:
    text = _sanitize_json_text(raw_text)

    for candidate in (text, re.sub(r",\s*([}\]])", r"\1", text)):
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass

    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.S | re.I)
    if fence_match:
        inner = _sanitize_json_text(fence_match.group(1))
        for candidate in (inner, re.sub(r",\s*([}\]])", r"\1", inner)):
            try:
                parsed = json.loads(candidate)
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                pass

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        candidate = text[start : end + 1]
        for attempt_txt in (candidate, re.sub(r",\s*([}\]])", r"\1", candidate)):
            try:
                parsed = json.loads(attempt_txt)
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                pass

    fallback = _regex_fallback_extract(text)
    if fallback.get("title") or fallback.get("category"):
        return fallback

    raise ValueError(f"JSON tidak valid. Cuplikan mentah: {repr(raw_text[:200])}")


def normalize_ai_result(raw: dict, image_path: Path) -> dict:
    fallback_title = re.sub(r"[_\-\(\)\d]+", " ", image_path.stem).strip().title() or "Produk Mulyoharjo Furniture Jepara"
    title = clean_text(raw.get("title")) or fallback_title
    category = clean_text(raw.get("category"))
    material = clean_text(raw.get("material"))
    finishing = clean_text(raw.get("finishing"))
    color = clean_text(raw.get("color"))
    style = clean_text(raw.get("style"))
    description = clean_text(raw.get("description"))

    # Guardrail aturan kayu Mulyoharjo: desain klasik wajib Jati/Mahoni; Suar khusus meja papan jumbo tebal
    combined_ctx = f"{title} {category} {style} {finishing} {color}".lower()
    is_classic_or_carved = any(k in combined_ctx for k in ("klasik", "classic", "ukir", "pintu", "lemari", "sofa", "wall panel", "gebyok"))
    is_jumbo_table = any(k in combined_ctx for k in ("meja", "table", "slab", "live edge", "bangku", "bench"))
    if ("suar" in material.lower() or "trembesi" in material.lower()) and (is_classic_or_carved or not is_jumbo_table):
        if any(k in combined_ctx for k in ("duco", "putih", "krem", "gold", "emas", "silver", "hitam", "french", "american")):
            material = "Kayu Mahoni"
        else:
            material = "Kayu Jati"
    extra = clean_text(raw.get("extra"))

    # Label ketat HANYA nama barang saja (Pintu, Lemari, Meja Makan, dll.)
    labels = extract_item_only_labels(category, title)
    if not category and labels:
        category = labels[0]

    seo_slug = slugify(clean_text(raw.get("seo_slug")) or title, limit=60)

    seo_alt = clean_text(raw.get("seo_alt"))
    if not seo_alt:
        alt_bits = [title]
        if color and color.lower() not in title.lower():
            alt_bits.append(f"warna {color}")
        if finishing and finishing.lower() not in title.lower():
            alt_bits.append(f"finishing {finishing}")
        seo_alt = f"{', '.join(alt_bits)} - Mulyoharjo Furniture Jepara"

    seo_title = clean_text(raw.get("seo_title"))
    if not seo_title:
        seo_title = f"{title} | Mulyoharjo Furniture"

    raw_prefix = re.sub(r"[^A-Za-z]", "", clean_text(raw.get("sku_prefix"))).upper()
    sku_prefix = raw_prefix[:3] if len(raw_prefix) >= 2 else "PRD"

    return {
        "title": title,
        "category": category,
        "material": material,
        "finishing": finishing,
        "color": color,
        "style": style,
        "description": description,
        "extra": extra,
        "seo_alt": seo_alt[:145],
        "seo_title": seo_title[:110],
        "seo_slug": seo_slug,
        "labels": labels,
        "price": re.sub(r"\D", "", clean_text(raw.get("price"))) or "4500000",
        "sku_prefix": sku_prefix,
        "source_image": image_path.name,
    }


def extract_ollama_text(resp_data: dict) -> str:
    msg = resp_data.get("message")
    if isinstance(msg, dict):
        content = (msg.get("content") or "").strip()
        if content:
            return content
        thinking = (msg.get("thinking") or "").strip()
        if thinking:
            return thinking
    return (resp_data.get("response") or "").strip()


def analyze_image_local(
    image_path: Path,
    model: str = DEFAULT_OLLAMA_MODEL,
    host: str = DEFAULT_OLLAMA_HOST,
    custom_hint: str = "",
    timeout: int = 420,
    max_side: int = 336,
    cache_path: Path | None = DEFAULT_CACHE_FILE,
    use_cache: bool = True,
    retries: int = 2,
) -> dict:
    image_path = Path(image_path)
    if not image_path.exists() or not image_path.is_file():
        raise FileNotFoundError(f"File gambar tidak ditemukan: {image_path}")

    cache_key = make_cache_key(image_path, model)
    cache_data = load_json_dict(cache_path) if (use_cache and cache_path) else {}
    if use_cache and cache_key in cache_data:
        cached = dict(cache_data[cache_key])
        cached["from_cache"] = True
        return cached

    img_b64 = encode_image_optimized(image_path, max_side=max_side)
    fname_hint = infer_filename_hint(image_path)
    user_prompt = (
        f"Foto: '{image_path.name}'. Identifikasi nama barang, jenis kayu (suar/trembesi vs jati vs mahoni/lainnya), "
        "warna, finishing, gaya desain, serta buat seo_alt, seo_title, dan seo_slug yang natural. Balas HANYA 1 JSON valid."
    )
    if fname_hint:
        user_prompt += f" Catatan file: {fname_hint} (tetap verifikasi sesuai gambar)."
    if custom_hint:
        user_prompt += f" Konteks: {custom_hint}"

    cpu_threads = max(2, os.cpu_count() or 4)
    endpoint = f"{host.rstrip('/')}/api/chat"
    last_err = None

    for attempt in range(1, max(1, retries) + 1):
        t0 = time.time()
        payload = {
            "model": model,
            "stream": False,
            "keep_alive": "30m",
            "options": {
                "temperature": 0.15,
                "num_predict": 520,
                "num_ctx": 1536,
                "num_batch": 256,
                "num_thread": cpu_threads,
            },
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt, "images": [img_b64]},
            ],
        }
        if attempt == 1 and "qwen3" not in model.lower():
            payload["format"] = "json"

        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                resp_data = json.loads(resp.read().decode("utf-8"))
            elapsed = round(time.time() - t0, 1)
            content = extract_ollama_text(resp_data)
            if not content:
                raise ValueError(
                    f"Respons kosong (done_reason={resp_data.get('done_reason')}, eval={resp_data.get('eval_count')})"
                )

            parsed = extract_json_object(content)
            result = normalize_ai_result(parsed, image_path)
            result["model"] = model
            result["elapsed_sec"] = elapsed
            result["from_cache"] = False

            if use_cache and cache_path:
                cache_data[cache_key] = result
                save_json_dict(cache_path, cache_data)
            return result
        except urllib.error.HTTPError as http_err:
            err_body = http_err.read().decode("utf-8", errors="ignore")
            last_err = RuntimeError(f"Ollama HTTP {http_err.code}: {err_body[:200]}")
        except Exception as exc:
            last_err = exc

        if attempt < retries:
            print(f"      [RETRY {attempt}/{retries}] Mencoba ulang '{image_path.name}' ({last_err})...", flush=True)
            time.sleep(1.5)

    raise RuntimeError(f"Gagal memproses '{image_path.name}' setelah {retries} percobaan: {last_err}")


def write_catalog_files(plan_items: list[dict], output_json: Path, output_csv: Path | None) -> None:
    output_json.write_text(
        json.dumps({"items": plan_items}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    if output_csv is not None:
        fieldnames = [
            "image_file", "seo_slug", "sku", "price", "title", "category", "material",
            "finishing", "color", "style", "seo_alt", "seo_title", "description", "extra", "labels",
        ]
        with output_csv.open("w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            for it in plan_items:
                writer.writerow(
                    {
                        "image_file": (it.get("image_files") or [""])[0],
                        "seo_slug": it.get("seo_slug", ""),
                        "sku": it.get("sku", ""),
                        "price": it.get("price", ""),
                        "title": it.get("title", ""),
                        "category": it.get("category", ""),
                        "material": it.get("material", ""),
                        "finishing": it.get("finishing", ""),
                        "color": it.get("color", ""),
                        "style": it.get("style", ""),
                        "seo_alt": it.get("seo_alt", ""),
                        "seo_title": it.get("seo_title", ""),
                        "description": it.get("ai_description", ""),
                        "extra": it.get("extra", ""),
                        "labels": ", ".join(it.get("labels") or []),
                    }
                )


def scan_folder_to_catalog(
    images_dir: Path,
    output_json: Path,
    output_csv: Path | None = None,
    model: str = DEFAULT_OLLAMA_MODEL,
    host: str = DEFAULT_OLLAMA_HOST,
    custom_hint: str = "",
    limit: int = 0,
    sku_brand_prefix: str = "MLY",
    timeout: int = 420,
    max_side: int = 336,
    use_cache: bool = True,
) -> list[dict]:
    files = list_candidate_images(images_dir)
    if not files:
        print(f"[INFO] Tidak ada gambar baru (belum tayang) di {images_dir}.")
        return []

    cache_data = load_json_dict(DEFAULT_CACHE_FILE) if use_cache else {}
    uncached = [p for p in files if make_cache_key(p, model) not in cache_data]
    to_process_new = set(uncached[:limit]) if limit > 0 else set(uncached)

    if to_process_new:
        ok, status_msg = check_ollama_ready(host=host, model=model)
        if not ok:
            raise RuntimeError(status_msg)
        pil_note = f"resize={max_side}px aktif" if Image is not None else "Pillow belum terpasang"
        print(f"[AI] {status_msg} ({pil_note}) | Gambar baru diproses: {len(to_process_new)}", flush=True)
    else:
        print(f"[AI] Semua {len(files)} gambar sudah ada di cache. Memperbarui JSON & CSV...", flush=True)

    # Muat seluruh daftar lama dari products_plan_ai.json DAN katalog_ai.csv (APPEND-ONLY)
    # Baris lama TIDAK PERNAH dihapus selama belum masuk posted_manifest.json (belum diupload Selenium).
    posted_manifest = load_posted_manifest()
    merged_ordered: list[dict] = []
    index_by_img: dict[str, int] = {}

    def register_existing(it: dict) -> None:
        f_list = it.get("image_files") or []
        if not f_list:
            return
        fn_low = str(f_list[0]).strip().lower()
        if not fn_low or fn_low in posted_manifest or fn_low in index_by_img:
            return
        index_by_img[fn_low] = len(merged_ordered)
        merged_ordered.append(it)

    if output_json.exists():
        try:
            prev = json.loads(output_json.read_text(encoding="utf-8"))
            for prev_it in (prev.get("items") or []):
                if isinstance(prev_it, dict):
                    register_existing(prev_it)
        except Exception:
            pass

    if output_csv is not None and output_csv.exists():
        try:
            with output_csv.open("r", encoding="utf-8-sig", newline="") as fh:
                for row in csv.DictReader(fh):
                    img_f = clean_text(row.get("image_file"))
                    if not img_f:
                        continue
                    lbls = [x.strip() for x in str(row.get("labels") or "").split(",") if x.strip()]
                    register_existing(
                        {
                            "title": clean_text(row.get("title")),
                            "base_title": clean_text(row.get("title")),
                            "sku": clean_text(row.get("sku")),
                            "base_sku": clean_text(row.get("sku")),
                            "count": 1,
                            "category": clean_text(row.get("category")),
                            "material": clean_text(row.get("material")),
                            "finishing": clean_text(row.get("finishing")),
                            "color": clean_text(row.get("color")),
                            "style": clean_text(row.get("style")),
                            "ai_description": clean_text(row.get("description")),
                            "extra": clean_text(row.get("extra")),
                            "seo_alt": clean_text(row.get("seo_alt")),
                            "seo_title": clean_text(row.get("seo_title")),
                            "seo_slug": clean_text(row.get("seo_slug")),
                            "labels": lbls,
                            "dimension": "",
                            "price": clean_text(row.get("price")),
                            "image_files": [img_f],
                        }
                    )
        except Exception:
            pass

    processed_new_count = 0
    for img_path in files:
        key = make_cache_key(img_path, model)
        if key in cache_data and use_cache:
            info = dict(cache_data[key])
            info["from_cache"] = True
        elif img_path in to_process_new:
            processed_new_count += 1
            print(f"[AI BARU {processed_new_count}/{len(to_process_new)}] Membaca: {img_path.name} ...", flush=True)
            info = analyze_image_local(
                image_path=img_path,
                model=model,
                host=host,
                custom_hint=custom_hint,
                timeout=timeout,
                max_side=max_side,
                use_cache=use_cache,
            )
        else:
            continue

        sku = get_or_assign_permanent_sku(img_path.name, prefix=sku_brand_prefix)
        item = {
            "title": info["title"],
            "base_title": info["title"],
            "sku": sku,
            "base_sku": sku,
            "count": 1,
            "category": info["category"],
            "material": info["material"],
            "finishing": info["finishing"],
            "color": info["color"],
            "style": info["style"],
            "ai_description": info["description"],
            "extra": info["extra"],
            "seo_alt": info["seo_alt"],
            "seo_title": info["seo_title"],
            "seo_slug": info["seo_slug"],
            "labels": info["labels"],
            "dimension": "",
            "price": info.get("price", ""),
            "image_files": [img_path.name],
        }
        fn_low = img_path.name.lower()
        if fn_low in index_by_img:
            # Perbarui di posisi aslinya tanpa mengubah urutan baris lama
            merged_ordered[index_by_img[fn_low]] = item
        else:
            # Tambahkan item baru di bagian bawah list (append-only, tidak menghapus baris lama)
            index_by_img[fn_low] = len(merged_ordered)
            merged_ordered.append(item)

        write_catalog_files(merged_ordered, output_json, output_csv)

        src_note = "cache" if info.get("from_cache") else f"{info.get('elapsed_sec', '?')} detik"
        print(
            f"      -> {item['title']} | SKU: {item['sku']} | Label: {item['labels']} ({src_note})",
            flush=True,
        )

    print(f"[OK] Total list siap di {output_json.name} & katalog_ai.csv: {len(merged_ordered)} item (baris lama tetap utuh).", flush=True)
    return merged_ordered


def main() -> None:
    parser = argparse.ArgumentParser(description="Local Vision AI Analyzer v3.1 — Mulyoharjo Furniture (Full SEO + Label Nama Barang)")
    parser.add_argument("--image", default="", help="Uji 1 file gambar")
    parser.add_argument("--images-dir", default=str(BASE_DIR / "images"), help="Folder gambar")
    parser.add_argument("--output-json", default=str(BASE_DIR / "products_plan_ai.json"), help="Output JSON")
    parser.add_argument("--output-csv", default=str(BASE_DIR / "katalog_ai.csv"), help="Output CSV")
    parser.add_argument("--model", default=os.getenv("OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL), help="Model Ollama (default: gemma3:4b)")
    parser.add_argument("--ollama-url", default=os.getenv("OLLAMA_HOST", DEFAULT_OLLAMA_HOST), help="URL Ollama")
    parser.add_argument("--hint", default="Produk furniture kayu suar/trembesi, jati, dan mahoni buatan Mulyoharjo Furniture Jepara.", help="Konteks tambahan")
    parser.add_argument("--limit", type=int, default=5, help="Maksimal gambar BARU diproses per run (0 = semua)")
    parser.add_argument("--sku-prefix", default="MLY", help="Prefix SKU brand (default: MLY)")
    parser.add_argument("--timeout", type=int, default=420, help="Timeout per gambar (detik)")
    parser.add_argument("--max-side", type=int, default=336, help="Maksimal sisi gambar px (default: 336)")
    parser.add_argument("--no-cache", action="store_true", help="Abaikan cache")
    parser.add_argument("--count-pending", action="store_true", help="Cetak jumlah gambar baru yang belum di-cache lalu keluar")
    parser.add_argument("--check", action="store_true", help="Cek status Ollama")
    args = parser.parse_args()

    if args.count_pending:
        print(count_uncached_images(Path(args.images_dir), model=args.model))
        return

    if args.check:
        ok, msg = check_ollama_ready(host=args.ollama_url, model=args.model)
        print(msg)
        sys.exit(0 if ok else 1)

    if args.image:
        ok, msg = check_ollama_ready(host=args.ollama_url, model=args.model)
        if not ok:
            print(f"[ERROR] {msg}")
            sys.exit(1)
        result = analyze_image_local(
            image_path=Path(args.image),
            model=args.model,
            host=args.ollama_url,
            custom_hint=args.hint,
            timeout=args.timeout,
            max_side=args.max_side,
            use_cache=not args.no_cache,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    scan_folder_to_catalog(
        images_dir=Path(args.images_dir),
        output_json=Path(args.output_json),
        output_csv=Path(args.output_csv) if args.output_csv else None,
        model=args.model,
        host=args.ollama_url,
        custom_hint=args.hint,
        limit=args.limit,
        sku_brand_prefix=args.sku_prefix,
        timeout=args.timeout,
        max_side=args.max_side,
        use_cache=not args.no_cache,
    )


if __name__ == "__main__":
    main()