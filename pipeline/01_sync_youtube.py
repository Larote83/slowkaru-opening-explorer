import json
import re
import sqlite3
import subprocess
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


def extract_episode_number(title: str, description: str) -> int | None:
    patterns = [
        r"(?:speedrun|slowkaru|part|number|episode|#)\s*#?\s*(\d{1,3})\b",
        r"\b(\d{1,3})!!",
    ]
    first_line = description.splitlines()[0] if description else ""
    for text in (title, first_line):
        for pat in patterns:
            m = re.search(pat, text, flags=re.IGNORECASE)
            if m:
                n = int(m.group(1))
                if 1 <= n <= 300:
                    return n
    return None


def fetch_video_metadata_and_subs(video_id: str) -> tuple[Path, Path | None]:
    out_tmpl = str(RAW_YT_DIR / f"{video_id}.%(ext)s")
    cmd = [
        "yt-dlp",
        "--skip-download",
        "--write-info-json",
        "--write-subs",
        "--write-auto-subs",
        "--sub-lang", "en",
        "--sub-format", "vtt",
        "-o", out_tmpl,
        f"https://www.youtube.com/watch?v={video_id}",
    ]
    subprocess.run(cmd, check=True)
    info_path = RAW_YT_DIR / f"{video_id}.info.json"
    vtt_candidates = sorted(RAW_YT_DIR.glob(f"{video_id}*.vtt"))
    return info_path, (vtt_candidates[0] if vtt_candidates else None)


def sync_youtube() -> None:
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")

    playlist = run_ytdlp_json(PLAYLIST_URL, flat=True)
    playlist_ids = {e["id"] for e in playlist.get("entries", []) if e and e.get("id")}

    extra_ids: set[str] = set()
    try:
        search_res = run_ytdlp_json(CHANNEL_SEARCH_URL, flat=True)
        for e in search_res.get("entries", []):
            if not e or not e.get("id"):
                continue
            dur = e.get("duration") or 0
            if dur >= 180 and "slowkaru" in (e.get("title") or "").lower():
                extra_ids.add(e["id"])
    except subprocess.CalledProcessError:
        pass

    all_ids = playlist_ids | extra_ids
    existing = {
        row[0]: row[1]
        for row in conn.execute("SELECT video_id, processing_status FROM episodes")
    }

    for vid in sorted(all_ids):
        in_pl = 1 if vid in playlist_ids else 0
        if vid in existing and existing[vid] in ("metadata_fetched", "segmented", "matched", "audited"):
            conn.execute("UPDATE episodes SET in_official_playlist = ? WHERE video_id = ?", (in_pl, vid))
            continue

        info_path, vtt_path = fetch_video_metadata_and_subs(vid)
        info = json.loads(info_path.read_text(encoding="utf-8"))
        title = info.get("title", "")
        desc = info.get("description", "")
        ep_num = extract_episode_number(title, desc)
        upload = info.get("upload_date")
        pub_iso = f"{upload[:4]}-{upload[4:6]}-{upload[6:]}" if upload and len(upload) == 8 else None

        conn.execute(
            """
            INSERT INTO episodes (
                video_id, episode_number, in_official_playlist, title, url,
                published_at, duration_sec, description, chapters_json,
                thumbnail_url, has_subtitles, subtitle_path, raw_info_path,
                processing_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'metadata_fetched')
            ON CONFLICT(video_id) DO UPDATE SET
                episode_number = COALESCE(excluded.episode_number, episodes.episode_number),
                in_official_playlist = excluded.in_official_playlist,
                title = excluded.title,
                description = excluded.description,
                chapters_json = excluded.chapters_json,
                has_subtitles = excluded.has_subtitles,
                subtitle_path = excluded.subtitle_path,
                updated_at = datetime('now')
            """,
            (
                vid,
                ep_num,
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
            ),
        )
        if ep_num is None:
            conn.execute(
                "INSERT INTO issues (video_id, severity, category, description) VALUES (?, 'warning', 'numbering', ?)",
                (vid, f"Episodio sin número explícito en título/descripción: {title}"),
            )
        conn.commit()
    conn.close()


if __name__ == "__main__":
    sync_youtube()
