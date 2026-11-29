# -*- coding: utf-8 -*-
"""
AUTO-SYNC 24 JAM PRO v3.0 — MULYOHARJO FURNITURE (GitHub Olah Data AI + Upload Langsung Selenium)
Alur bersih tanpa Email/SMTP:
1. GitHub (`yonleon/slk`) KHUSUS mengolah data AI (`products_plan_ai.json`, `katalog_ai.csv`, `sku_registry.json`).
2. Data di list TIDAK PERNAH dihapus selama belum sukses diupload oleh Selenium (`blogger_selenium_auto_upload.py`).
3. PC Lokal menjalankan jadwal acak otomatis 24 jam (`--daily-target 30`):
   - Auto Pull daftar hasil AI terbaru dari GitHub tiap 2 menit.
   - Auto Push foto baru di `images/` & `posted_manifest.json` (hanya diperbarui setelah Selenium sukses publish).
   - Saat slot acak tiba, langsung menjalankan `blogger_selenium_auto_upload.py` (profil bot terpisah `chrome_bot_profile`).
"""

import argparse
import datetime
import json
from pathlib import Path
import random
import subprocess
import sys
import time

import full_auto_blogger as fab

BASE_DIR = Path(__file__).resolve().parent
IMAGES_DIR = BASE_DIR / "images"
PLAN_AI_FILE = BASE_DIR / "products_plan_ai.json"
POSTED_LOG_FILE = BASE_DIR / "posted_log.json"
MANIFEST_FILE = BASE_DIR / "posted_manifest.json"
SCHEDULE_STATE_FILE = BASE_DIR / "daily_schedule_state.json"
SYNC_LOG_FILE = BASE_DIR / "sync_24jam.log"
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}


def log(msg: str) -> None:
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    try:
        with SYNC_LOG_FILE.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except Exception:
        pass


def run_cmd(cmd: list[str], cwd: Path = BASE_DIR, timeout: int = 180) -> tuple[int, str, str]:
    proc = subprocess.run(
        cmd,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    return proc.returncode, (proc.stdout or "").strip(), (proc.stderr or "").strip()


def generate_random_24h_slots(
    target_date: datetime.date,
    daily_target: int,
    start_hour: int = 0,
    end_hour: int = 24,
) -> list[dict]:
    n = max(1, int(daily_target))
    start_sec = max(0, min(23, int(start_hour))) * 3600
    end_sec = max(start_sec + 3600, min(24, int(end_hour)) * 3600)
    bucket = (end_sec - start_sec) / n

    rng = random.SystemRandom()
    day_start = datetime.datetime.combine(target_date, datetime.time(0, 0, 0))
    slots: list[dict] = []
    for i in range(n):
        chosen_sec = int(rng.uniform(start_sec + (i + 0.15) * bucket, start_sec + (i + 0.85) * bucket))
        slot_dt = day_start + datetime.timedelta(seconds=chosen_sec)
        slots.append(
            {
                "index": i + 1,
                "scheduled_at": slot_dt.isoformat(timespec="seconds"),
                "done": False,
                "posted_at": "",
            }
        )
    return slots


def save_daily_schedule(state: dict) -> None:
    SCHEDULE_STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def load_or_create_daily_schedule(daily_target: int, start_hour: int = 0, end_hour: int = 24) -> dict:
    today_str = datetime.date.today().isoformat()
    if SCHEDULE_STATE_FILE.exists():
        try:
            data = json.loads(SCHEDULE_STATE_FILE.read_text(encoding="utf-8"))
            if (
                isinstance(data, dict)
                and data.get("date") == today_str
                and int(data.get("daily_target", 0)) == int(daily_target)
                and isinstance(data.get("slots"), list)
                and len(data["slots"]) == int(daily_target)
            ):
                return data
        except Exception:
            pass

    now = datetime.datetime.now()
    slots = generate_random_24h_slots(now.date(), daily_target, start_hour, end_hour)
    cutoff = now - datetime.timedelta(minutes=15)
    skipped_past = 0
    for s in slots:
        if datetime.datetime.fromisoformat(s["scheduled_at"]) < cutoff:
            s["done"] = True
            s["posted_at"] = "skipped_past"
            skipped_past += 1

    state = {
        "date": today_str,
        "daily_target": int(daily_target),
        "start_hour": int(start_hour),
        "end_hour": int(end_hour),
        "slots": slots,
    }
    save_daily_schedule(state)
    remaining = [s for s in slots if not s["done"]]
    preview = ", ".join(s["scheduled_at"][11:16] for s in remaining[:6])
    log(f"[JADWAL 24 JAM] Dibuat {daily_target} slot acak ({today_str}) | Tersisa: {len(remaining)} | Lewat: {skipped_past}")
    if preview:
        log(f"[JADWAL BERIKUTNYA] {preview}{' ...' if len(remaining) > 6 else ''}")
    return state


def get_next_due_slot(state: dict) -> tuple[dict | None, str]:
    now = datetime.datetime.now()
    for s in state.get("slots", []):
        if s.get("done"):
            continue
        slot_dt = datetime.datetime.fromisoformat(s["scheduled_at"])
        if now >= slot_dt:
            return s, s["scheduled_at"][11:19]
        return None, s["scheduled_at"][11:19]
    return None, "selesai hari ini"


def load_posted_image_names() -> set[str]:
    names: set[str] = set()
    if POSTED_LOG_FILE.exists():
        try:
            data = json.loads(POSTED_LOG_FILE.read_text(encoding="utf-8"))
            for entry in data.get("posted", []):
                for key in ("original_images", "source_images", "moved_images"):
                    for val in entry.get(key) or []:
                        n = Path(str(val)).name.strip().lower()
                        if n:
                            names.add(n)
        except Exception:
            pass
    return names


def sync_manifest_file() -> bool:
    posted_names = sorted(load_posted_image_names())
    old_names: list[str] = []
    if MANIFEST_FILE.exists():
        try:
            old_data = json.loads(MANIFEST_FILE.read_text(encoding="utf-8"))
            old_names = sorted(str(x).strip().lower() for x in old_data.get("posted_images", []))
        except Exception:
            pass
    if posted_names == old_names and MANIFEST_FILE.exists():
        return False

    MANIFEST_FILE.write_text(
        json.dumps(
            {
                "updated_at": datetime.datetime.now().isoformat(timespec="seconds"),
                "posted_images": posted_names,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return True


def git_pull_latest() -> bool:
    code, out, err = run_cmd(["git", "pull", "--rebase", "--autostash", "origin", "main"])
    if code != 0:
        log(f"[WARN] git pull gagal: {err or out}")
        run_cmd(["git", "rebase", "--abort"])
        return False
    if "Already up to date" not in out:
        log(f"[SYNC PULL] Data terbaru ditarik dari GitHub: {out.splitlines()[-1] if out else 'OK'}")
    return True


def git_push_images_and_manifest() -> bool:
    sync_manifest_file()
    run_cmd(["git", "add", "-A", "images/", "posted_manifest.json"])
    code_diff, _, _ = run_cmd(["git", "diff", "--cached", "--quiet"])
    if code_diff == 0:
        return False

    log("[SYNC PUSH] Mengirim foto baru / pembaruan manifest ke GitHub...")
    commit_msg = f"sync(mulyoharjo): auto-push images & manifest {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}"
    c_code, c_out, c_err = run_cmd(["git", "commit", "-m", commit_msg])
    if c_code != 0:
        log(f"[WARN] git commit dilewati: {c_err or c_out}")
        return False

    p_code, p_out, p_err = run_cmd(["git", "push", "origin", "main"])
    if p_code != 0:
        log(f"[WARN] git push gagal, coba pull --rebase lalu push ulang: {p_err or p_out}")
        git_pull_latest()
        p_code2, _, p_err2 = run_cmd(["git", "push", "origin", "main"])
        if p_code2 != 0:
            log(f"[ERROR] git push tetap gagal: {p_err2}")
            return False

    log("[SYNC OK] Foto baru terkirim ke GitHub -> AI GitHub akan otomatis mengolah datanya.")
    return True


def count_ready_unposted_ai_items() -> int:
    if not PLAN_AI_FILE.exists():
        return 0
    try:
        plan = json.loads(PLAN_AI_FILE.read_text(encoding="utf-8"))
        items = plan.get("items", []) if isinstance(plan, dict) else []
    except Exception:
        return 0

    posted_names = load_posted_image_names()
    local_existing = {
        p.name.lower() for p in IMAGES_DIR.iterdir()
        if p.is_file() and p.suffix.lower() in IMAGE_EXTS
    } if IMAGES_DIR.exists() else set()

    ready = 0
    for it in items:
        orig_names = [str(x).strip().lower() for x in (it.get("image_files") or [])]
        if any(n in posted_names for n in orig_names):
            continue
        # Cocokkan baik nama file asli maupun yang sudah di-rename SEO
        candidates = list(orig_names)
        slug_val = fab.slugify(fab.clean(it.get("seo_slug")) or fab.clean(it.get("title")), limit=60)
        if slug_val:
            for ext in (".webp", ".jpg", ".jpeg", ".png", ".gif"):
                candidates.append(f"{slug_val}{ext}")
        if any(c in local_existing and c not in posted_names for c in candidates):
            ready += 1
    return ready


def trigger_selenium_blogger_post(profile: str, publish: bool) -> bool:
    cmd = [
        sys.executable,
        str(BASE_DIR / "blogger_selenium_auto_upload.py"),
        "--profile", profile,
        "--plan", str(PLAN_AI_FILE.name),
        "--limit", "1",
    ]
    if not publish:
        cmd.append("--draft-only")

    log(f"[SELENIUM POST] Menjalankan upload + publish Mulyoharjo Furniture (publish={publish})...")
    proc = subprocess.run(cmd, cwd=str(BASE_DIR))
    if proc.returncode == 0:
        log("[SELENIUM OK] Artikel tayang & foto dipindah ke images_posted/.")
        return True
    log(f"[SELENIUM ERROR] blogger_selenium_auto_upload.py keluar dengan kode {proc.returncode}.")
    return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Daemon Auto-Sync 24 Jam Pro v3.0 (GitHub Data + Selenium Upload)")
    parser.add_argument("--profile", default="mulyoharjo", help="Profil toko Blogger (default: mulyoharjo)")
    parser.add_argument("--daily-target", type=int, default=30, help="Target jumlah posting acak per 24 jam (default: 30)")
    parser.add_argument("--start-hour", type=int, default=0, help="Jam mulai tayang (0-23, default: 0)")
    parser.add_argument("--end-hour", type=int, default=24, help="Jam selesai tayang (1-24, default: 24)")
    parser.add_argument("--sync-interval", type=int, default=120, help="Jeda cek auto-push/pull GitHub dalam detik (default: 120)")
    parser.add_argument("--draft-only", action="store_true", help="Simpan sebagai Draft (tanpa flag = langsung Publish)")
    parser.add_argument("--sync-only", action="store_true", help="Hanya auto-push/pull data GitHub tanpa menjalankan Selenium")
    parser.add_argument("--once", action="store_true", help="Jalankan 1 putaran lalu berhenti")
    args = parser.parse_args()

    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    log("============================================================")
    log("AUTO-SYNC 24 JAM PRO v3.0 - MULYOHARJO FURNITURE")
    log("GitHub = Khusus Olah Data AI | Lokal = Upload Langsung Selenium (Tanpa Email/SMTP)")
    log(f"Target Harian: {args.daily_target} gambar acak ({args.start_hour:02d}:00 - {args.end_hour:02d}:00) | Sync: {args.sync_interval}s")
    log("============================================================")

    while True:
        try:
            schedule_state = load_or_create_daily_schedule(args.daily_target, args.start_hour, args.end_hour)
            git_pull_latest()
            git_push_images_and_manifest()

            if not args.sync_only:
                due_slot, next_time_str = get_next_due_slot(schedule_state)
                ready_count = count_ready_unposted_ai_items()
                if due_slot is not None and ready_count > 0:
                    log(
                        f"[SLOT #{due_slot['index']}/{args.daily_target}] Waktunya tayang via Selenium "
                        f"(jadwal {due_slot['scheduled_at'][11:19]} | antrian siap: {ready_count} foto)..."
                    )
                    ok = trigger_selenium_blogger_post(profile=args.profile, publish=not args.draft_only)
                    if ok:
                        due_slot["done"] = True
                        due_slot["posted_at"] = datetime.datetime.now().isoformat(timespec="seconds")
                        save_daily_schedule(schedule_state)
                        git_push_images_and_manifest()
                elif due_slot is not None and ready_count == 0:
                    log(f"[MENUNGGU DATA AI] Slot #{due_slot['index']} sudah tiba, menunggu data baru dari GitHub...")
                else:
                    done_today = sum(
                        1 for s in schedule_state["slots"]
                        if s.get("done") and s.get("posted_at") != "skipped_past"
                    )
                    log(
                        f"[STANDBY] Tayang hari ini: {done_today} | List siap Selenium: {ready_count} | "
                        f"Jadwal acak berikutnya: {next_time_str}"
                    )
        except KeyboardInterrupt:
            log("Dihentikan oleh pengguna (Ctrl+C).")
            break
        except Exception as exc:
            log(f"[ERROR LOOP] {exc}")

        if args.once:
            break
        time.sleep(max(30, args.sync_interval))


if __name__ == "__main__":
    main()
