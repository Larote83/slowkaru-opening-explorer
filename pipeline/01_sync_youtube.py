import argparse
import json
import re
import sqlite3
import subprocess
import time
from pathlib import Path

PLAYLIST_URL = "https://www.youtube.com/playlist?list=PL4KCWZ5Ti2H4hFLv7HBwVzYflOrUZ3qum"
CHANNEL_SEARCH_URL = "https://www.youtube.com/@GMHikaru/search?query=slowkaru"
DB_PATH = Path("data/slowkaru.db")
RAW_YT_DIR = Path("data/raw/youtube")
RAW_YT_DIR.mkdir(parents=True, exist_ok=True)


def run_ytdlp_json(url: str, flat: bool = True) -> dict:
    cmd = ["yt-dlp", "--dump-single-json", "--no-warnings"]
    if flat:
        cmd.append("--flat-playlist")
    cmd.append(url)
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return json.loads(res.stdout)


def extract_episode_number(title: str, description: str) -> tuple[int | None, str | None]:
    """Return (episode_number, source_field) from title or first lines of description."""
    patterns = [
        r"(?:master\s+slowkaru|slowkaru|educational\s+speedrun|rapid\s+speedrun|speedrun|educational|series|rapid|part|number|episode|#)\s*#?\s*(\d{1,3})\b",
        r"\b(\d{1,3})!!",
    ]
    desc_lines = [ln.strip() for ln in (description or "").splitlines() if ln.strip()][:3]
    candidates = [("title", title or "")] + [("description", ln) for ln in desc_lines]
    for src, text in candidates:
        for pat in patterns:
            m = re.search(pat, text, flags=re.IGNORECASE)
            if m:
                n = int(m.group(1))
                if 1 <= n <= 300:
                    return n, src
    return None, None


def find_vtt(video_id: str) -> Path | None:
    vtt_candidates = sorted(RAW_YT_DIR.glob(f"{video_id}*.vtt"))
    if not vtt_candidates:
        return None
    for p in vtt_candidates:
        if p.name == f"{video_id}.en.vtt":
            return p
    return vtt_candidates[0]


def fetch_missing_info_json(video_ids: list[str]) -> dict[str, str]:
    """Batch-fetch .info.json for all videos missing local metadata."""
    missing = [vid for vid in video_ids if not (RAW_YT_DIR / f"{vid}.info.json").exists()]
    errors: dict[str, str] = {}
    if not missing:
        print("All .info.json files already exist locally.", flush=True)
        return errors

    print(f"Batch-fetching .info.json for {len(missing)} videos...", flush=True)
    out_tmpl = str(RAW_YT_DIR / "%(id)s.%(ext)s")
    urls = [f"https://www.youtube.com/watch?v={vid}" for vid in missing]
    cmd = [
        "yt-dlp",
        "--skip-download",
        "--no-warnings",
        "--ignore-errors",
        "--write-info-json",
        "--sleep-requests", "1",
        "-o", out_tmpl,
        *urls,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 and res.stderr:
        for line in res.stderr.splitlines():
            if "ERROR:" in line:
                print(line, flush=True)
    for vid in missing:
        if not (RAW_YT_DIR / f"{vid}.info.json").exists():
            errors[vid] = f"Failed to fetch .info.json for {vid}"
    print(f"Metadata batch complete: {len(missing) - len(errors)}/{len(missing)} fetched.", flush=True)
    return errors


def fetch_single_vtt(video_id: str, retry_wait: int = 30) -> tuple[Path | None, str | None, bool]:
    """Attempt to download English .vtt subtitles for one video.

    Returns (vtt_path, error_msg, is_rate_limited).
    """
    existing = find_vtt(video_id)
    if existing is not None:
        return existing, None, False

    out_tmpl = str(RAW_YT_DIR / f"{video_id}.%(ext)s")
    url = f"https://www.youtube.com/watch?v={video_id}"
    cmd = [
        "yt-dlp",
        "--skip-download",
        "--no-warnings",
        "--write-subs",
        "--write-auto-subs",
        "--sub-lang", "en",
        "--sub-format", "vtt",
        "--sleep-subtitles", "3",
        "-o", out_tmpl,
        url,
    ]

    for attempt in (1, 2):
        res = subprocess.run(cmd, capture_output=True, text=True)
        vtt_path = find_vtt(video_id)
        if vtt_path is not None:
            return vtt_path, None, False
        stderr = (res.stderr or "").strip()
        last_err = stderr.splitlines()[-1] if stderr else f"yt-dlp exit {res.returncode}"
        is_429 = "429" in stderr or "Too Many Requests" in stderr
        if is_429 and attempt == 1:
            print(f"[429] {video_id}: pausing {retry_wait}s before retry...", flush=True)
            time.sleep(retry_wait)
            continue
        if res.returncode == 0 and not stderr:
            # Video genuinely has no English subtitles
            return None, None, False
        return None, last_err, is_429

    return None, "Subtitle download exhausted retries", True


def upsert_issue(
    conn: sqlite3.Connection,
    video_id: str | None,
    severity: str,
    category: str,
    description: str,
) -> None:
    row = conn.execute(
        """
        SELECT issue_id FROM issues
        WHERE COALESCE(video_id, '') = COALESCE(?, '')
          AND category = ?
          AND description = ?
        """,
        (video_id, category, description),
    ).fetchone()
    if row is None:
        conn.execute(
            """
            INSERT INTO issues (video_id, severity, category, description)
            VALUES (?, ?, ?, ?)
            """,
            (video_id, severity, category, description),
        )


def sync_youtube(subs_only: bool = False, skip_subs: bool = False, sub_pause_sec: float = 6.0) -> None:
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")

    cur = conn.execute(
        "INSERT INTO processing_jobs (stage, target, status) VALUES ('sync_youtube', ?, 'running')",
        (PLAYLIST_URL,),
    )
    job_id = cur.lastrowid
    conn.commit()

    try:
        if not subs_only:
            playlist = run_ytdlp_json(PLAYLIST_URL, flat=True)
            (RAW_YT_DIR / "_playlist_official.json").write_text(
                json.dumps(playlist, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            playlist_entries = [e for e in playlist.get("entries", []) if e and e.get("id")]
            playlist_order = {e["id"]: idx for idx, e in enumerate(playlist_entries, start=1)}
            playlist_ids = set(playlist_order.keys())

            extra_ids: set[str] = set()
            search_error: str | None = None
            try:
                search_res = run_ytdlp_json(CHANNEL_SEARCH_URL, flat=True)
                (RAW_YT_DIR / "_channel_search_slowkaru.json").write_text(
                    json.dumps(search_res, ensure_ascii=False, indent=2), encoding="utf-8"
                )
                for e in search_res.get("entries", []):
                    if not e or e.get("ie_key") != "Youtube" or not e.get("id"):
                        continue
                    dur = e.get("duration") or 0
                    title = (e.get("title") or "").lower()
                    desc = (e.get("description") or "").lower()
                    if dur >= 180 and ("slowkaru" in title or "slowkaru" in desc):
                        extra_ids.add(e["id"])
            except subprocess.CalledProcessError as exc:
                search_error = str(exc)

            all_ids = playlist_ids | extra_ids
            ordered_ids = sorted(
                all_ids, key=lambda v: (0, playlist_order[v]) if v in playlist_order else (1, v)
            )
            print(
                f"Discovered {len(playlist_ids)} playlist videos, {len(extra_ids - playlist_ids)} channel-only extras -> {len(ordered_ids)} total.",
                flush=True,
            )

            # Pass 1: Fetch all missing .info.json files
            meta_errors = fetch_missing_info_json(ordered_ids)

            for idx, vid in enumerate(ordered_ids, start=1):
                in_pl = 1 if vid in playlist_ids else 0
                info_path = RAW_YT_DIR / f"{vid}.info.json"
                if not info_path.exists():
                    print(f"[{idx:02d}/{len(ordered_ids)}] {vid} MISSING .info.json", flush=True)
                    continue

                info = json.loads(info_path.read_text(encoding="utf-8"))
                title = info.get("title", "")
                desc = info.get("description", "")
                ep_num, ep_src = extract_episode_number(title, desc)
                upload = info.get("upload_date")
                pub_iso = f"{upload[:4]}-{upload[4:6]}-{upload[6:]}" if upload and len(upload) == 8 else None
                vtt_path = find_vtt(vid)

                notes_parts: list[str] = []
                pending_issues: list[tuple[str, str, str]] = []

                if not in_pl:
                    notes_parts.append("Detectado en búsqueda de @GMHikaru; ausente de la playlist oficial.")
                    pending_issues.append(
                        (
                            "info",
                            "playlist_gap",
                            f"Episodio publicado en @GMHikaru pero ausente de la playlist oficial: {title}",
                        )
                    )

                if ep_num is None and vid == "TuiOXPJ99oM":
                    ep_num = 52
                    ep_src = "inferred_playlist_chronology"
                    notes_parts.append(
                        "Número de episodio #52 asignado por posición en playlist (52) y cronología entre #51 y #53; ausente en título y descripción."
                    )
                    pending_issues.append(
                        (
                            "warning",
                            "numbering",
                            f"Episodio sin número explícito en título/descripción (asignado #52 por orden cronológico/playlist): {title}",
                        )
                    )
                elif ep_num is None:
                    pending_issues.append(
                        (
                            "warning",
                            "numbering",
                            f"Episodio sin número explícito en título/descripción: {title}",
                        )
                    )

                ep_label = f"#{ep_num}" if ep_num is not None else None
                notes = " ".join(notes_parts) if notes_parts else None

                # Insert/update episode FIRST to satisfy foreign keys on issues
                conn.execute(
                    """
                    INSERT INTO episodes (
                        video_id, episode_number, episode_label, in_official_playlist, title, url,
                        published_at, duration_sec, description, chapters_json,
                        thumbnail_url, has_subtitles, subtitle_path, raw_info_path,
                        processing_status, notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'metadata_fetched', ?)
                    ON CONFLICT(video_id) DO UPDATE SET
                        episode_number = COALESCE(excluded.episode_number, episodes.episode_number),
                        episode_label = COALESCE(excluded.episode_label, episodes.episode_label),
                        in_official_playlist = excluded.in_official_playlist,
                        title = excluded.title,
                        published_at = excluded.published_at,
                        duration_sec = excluded.duration_sec,
                        description = excluded.description,
                        chapters_json = excluded.chapters_json,
                        thumbnail_url = excluded.thumbnail_url,
                        has_subtitles = MAX(episodes.has_subtitles, excluded.has_subtitles),
                        subtitle_path = COALESCE(excluded.subtitle_path, episodes.subtitle_path),
                        raw_info_path = excluded.raw_info_path,
                        notes = COALESCE(excluded.notes, episodes.notes),
                        updated_at = datetime('now')
                    """,
                    (
                        vid,
                        ep_num,
                        ep_label,
                        in_pl,
                        title,
                        f"https://www.youtube.com/watch?v={vid}",
                        pub_iso,
                        info.get("duration"),
                        desc,
                        json.dumps(info.get("chapters") or [], ensure_ascii=False),
                        info.get("thumbnail"),
                        1 if vtt_path else 0,
                        str(vtt_path) if vtt_path else None,
                        str(info_path),
                        notes,
                    ),
                )
                for sev, cat, desc_msg in pending_issues:
                    upsert_issue(conn, vid, sev, cat, desc_msg)
                conn.commit()
                print(
                    f"[meta {idx:02d}/{len(ordered_ids)}] {vid} | ep={ep_num} ({ep_src}) | pl={in_pl} | pub={pub_iso} | vtt={'yes' if vtt_path else 'pending'}",
                    flush=True,
                )
        else:
            ordered_ids = [
                row[0]
                for row in conn.execute(
                    "SELECT video_id FROM episodes ORDER BY COALESCE(episode_number, 9999), published_at"
                )
            ]
            playlist_ids = set()
            extra_ids = set()
            meta_errors = {}
            search_error = None

        # Pass 2: Download missing English .vtt subtitles with circuit breaker on HTTP 429
        sub_ok = 0
        sub_failed_429 = 0
        sub_missing = 0
        consecutive_429 = 0
        circuit_broken = False
        last_429_err = "ERROR: Unable to download video subtitles for 'en': HTTP Error 429: Too Many Requests"

        if not skip_subs:
            for idx, vid in enumerate(ordered_ids, start=1):
                existing_vtt = find_vtt(vid)
                if existing_vtt is not None:
                    conn.execute(
                        "UPDATE episodes SET has_subtitles = 1, subtitle_path = ?, updated_at = datetime('now') WHERE video_id = ?",
                        (str(existing_vtt), vid),
                    )
                    sub_ok += 1
                    continue

                if circuit_broken:
                    sub_failed_429 += 1
                    upsert_issue(
                        conn,
                        vid,
                        "warning",
                        "subtitles_rate_limit",
                        f"Descarga de subtítulos pausada por límite de cuota de YouTube (HTTP 429): {last_429_err}. Reintentar más tarde con `python3 pipeline/01_sync_youtube.py --subs-only`.",
                    )
                    continue

                vtt_path, err, is_429 = fetch_single_vtt(vid)
                if vtt_path is not None:
                    consecutive_429 = 0
                    sub_ok += 1
                    conn.execute(
                        "UPDATE episodes SET has_subtitles = 1, subtitle_path = ?, updated_at = datetime('now') WHERE video_id = ?",
                        (str(vtt_path), vid),
                    )
                    # Resolve any previous rate-limit issue for this video
                    conn.execute(
                        "UPDATE issues SET resolved = 1 WHERE video_id = ? AND category = 'subtitles_rate_limit'",
                        (vid,),
                    )
                    conn.commit()
                    print(f"[subs {idx:02d}/{len(ordered_ids)}] {vid}: OK ({vtt_path.name})", flush=True)
                elif is_429:
                    consecutive_429 += 1
                    sub_failed_429 += 1
                    last_429_err = err or last_429_err
                    upsert_issue(
                        conn,
                        vid,
                        "warning",
                        "subtitles_rate_limit",
                        f"Error HTTP 429 al descargar subtítulos .vtt: {last_429_err}. Reintentar con pausa mediante `python3 pipeline/01_sync_youtube.py --subs-only`.",
                    )
                    conn.commit()
                    print(f"[subs {idx:02d}/{len(ordered_ids)}] {vid}: 429 ({consecutive_429}/3)", flush=True)
                    if consecutive_429 >= 3:
                        circuit_broken = True
                        print(
                            "Circuit breaker triggered after 3 consecutive HTTP 429 responses on YouTube timedtext. Recording remaining episodes as rate-limited.",
                            flush=True,
                        )
                elif err:
                    upsert_issue(
                        conn,
                        vid,
                        "warning",
                        "subtitles_fetch",
                        f"Error al descargar subtítulos .vtt: {err}",
                    )
                    conn.commit()
                    print(f"[subs {idx:02d}/{len(ordered_ids)}] {vid}: ERROR ({err})", flush=True)
                else:
                    sub_missing += 1
                    upsert_issue(
                        conn,
                        vid,
                        "info",
                        "subtitles_missing",
                        f"Sin subtítulos .vtt en inglés disponibles para {vid}.",
                    )
                    conn.commit()
                    print(f"[subs {idx:02d}/{len(ordered_ids)}] {vid}: no English subs", flush=True)

                time.sleep(sub_pause_sec)
            conn.commit()

        msg = (
            f"total={len(ordered_ids)}, meta_errors={len(meta_errors)}, "
            f"subs_ok={sub_ok}, subs_429={sub_failed_429}, subs_missing={sub_missing}"
        )
        if search_error:
            msg += f", search_error={search_error}"
        conn.execute(
            "UPDATE processing_jobs SET status = 'ok', finished_at = datetime('now'), message = ? WHERE job_id = ?",
            (msg, job_id),
        )
        conn.commit()
        print("DONE:", msg, flush=True)
    except Exception as exc:
        conn.execute(
            "UPDATE processing_jobs SET status = 'failed', finished_at = datetime('now'), message = ? WHERE job_id = ?",
            (str(exc), job_id),
        )
        conn.commit()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Sync Slowkaru YouTube episodes and subtitles.")
    parser.add_argument("--subs-only", action="store_true", help="Only retry missing .vtt subtitles.")
    parser.add_argument("--skip-subs", action="store_true", help="Fetch metadata only, skip subtitle downloads.")
    parser.add_argument("--sub-pause", type=float, default=6.0, help="Seconds to pause between subtitle downloads.")
    args = parser.parse_args()
    sync_youtube(subs_only=args.subs_only, skip_subs=args.skip_subs, sub_pause_sec=args.sub_pause)
