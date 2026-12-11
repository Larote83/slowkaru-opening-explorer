"""Export verified/audited Slowkaru dataset from SQLite to static web assets (web/public/data/).

Generates:
- web/public/data/catalog.json   (episodes, appearances with 6 timestamps, ES/EN openings, stats, coverage)
- web/public/data/epd_index.json (canonical 4-field EPD -> appearance_ids + continuations with counts)
- web/public/data/slowkaru_all.csv
- web/public/data/slowkaru_all.json
- web/public/data/slowkaru_all.pgn (with SlowkaruEpisode, YouTubeVideo &t=SEGUNDOSs, VerificationStatus)
- web/public/data/slowkaru.db      (consistent SQLite backup copy)

Strict data hygiene:
- Unused `ch355isgrt` games that never appeared in any Slowkaru episode are NEVER exported into
  the public catalog or EPD index.
- `third_party_example`, `hypothetical`, and `aborted` appearances remain clearly labeled via
  `appearance_type` and are excluded from the `played` opening explorer EPD index by default.
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import io
import json
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import chess
import chess.pgn

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

DB_PATH = Path("data/slowkaru.db")
OUT_DIR = Path("web/public/data")


def load_audit_module():
    spec = importlib.util.spec_from_file_location("audit04", ROOT_DIR / "pipeline" / "04_audit_coverage.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def youtube_timestamp_url(video_id: str, sec: int | None) -> str | None:
    if sec is None:
        return None
    return f"https://www.youtube.com/watch?v={video_id}&t={int(sec)}s"


def fmt_timestamp(sec: int | None) -> str:
    if sec is None:
        return ""
    s = int(sec)
    h, rem = divmod(s, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def build_pgn_with_slowkaru_headers(app: dict, pgn_raw: str) -> str:
    game = chess.pgn.read_game(io.StringIO(pgn_raw))
    if game is None:
        return ""
    eco = app.get("eco")
    original_eco = game.headers.get("ECO")
    if eco and eco != original_eco:
        if original_eco:
            game.headers["ECOChessCom"] = original_eco
        game.headers["ECO"] = eco
    game.headers["SlowkaruEpisode"] = str(app.get("episode_label") or f"#{app.get('episode_number') or '?'}")
    game.headers["SlowkaruVideoId"] = str(app["video_id"])
    game.headers["SlowkaruAppearanceOrder"] = str(app["appearance_order"])
    game.headers["SlowkaruAppearanceType"] = str(app["appearance_type"])
    if app.get("youtube_game_url"):
        game.headers["YouTubeVideo"] = app["youtube_game_url"]
    if app.get("youtube_analysis_url"):
        game.headers["YouTubeAnalysis"] = app["youtube_analysis_url"]
    if app.get("full_name_es"):
        game.headers["OpeningES"] = app["full_name_es"]
    if app.get("full_name_en"):
        game.headers["OpeningEN"] = app["full_name_en"]
    game.headers["VerificationStatus"] = f"{app['match_status']} / {app['timestamp_status']}"
    exporter = chess.pgn.StringExporter(headers=True, variations=False, comments=False)
    return game.accept(exporter).strip()


def export_all(
    db_path: Path = DB_PATH,
    out_dir: Path = OUT_DIR,
    epd_max_ply: int = 40,
    run_coverage_audit: bool = True,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)

    audit_report = None
    if run_coverage_audit:
        audit_mod = load_audit_module()
        audit_report = audit_mod.run_audit(db_path=db_path, mark_audited=False)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")

    try:
        # 1. Episodes
        ep_rows = conn.execute(
            """
            SELECT video_id, episode_number, episode_label, in_official_playlist,
                   title, url, published_at, duration_sec, thumbnail_url,
                   has_subtitles, processing_status, verification_status,
                   detected_games_count, notes
            FROM episodes
            ORDER BY COALESCE(episode_number, 9999), published_at, video_id
            """
        ).fetchall()
        episodes = [dict(r) for r in ep_rows]

        # 2. Evidences grouped by appearance_id
        ev_map: dict[int, list[dict]] = defaultdict(list)
        for er in conn.execute(
            "SELECT appearance_id, evidence_type, detail FROM verification_evidence ORDER BY evidence_id ASC"
        ).fetchall():
            ev_map[er["appearance_id"]].append(
                {"type": er["evidence_type"], "detail": er["detail"]}
            )

        # 3. Appearances joined with games + openings (strictly excluding unused ch355isgrt games!)
        app_rows = conn.execute(
            """
            SELECT
                va.appearance_id, va.video_id, va.game_uid, va.appearance_order,
                va.appearance_type, va.introduction_start_sec, va.game_start_sec,
                va.first_move_sec, va.game_end_sec, va.analysis_start_sec,
                va.analysis_end_sec, va.match_status, va.timestamp_status,
                va.observed_color, va.observed_elo_hint, va.observed_opening_hint,
                va.notes,
                e.episode_number, e.episode_label, e.title AS episode_title,
                e.published_at AS episode_published_at, e.duration_sec AS episode_duration_sec,
                g.source_url, g.played_at, g.time_class, g.time_control,
                g.white_username, g.black_username, g.white_elo, g.black_elo,
                g.hikaru_color, g.hikaru_elo, g.opponent_username, g.opponent_elo,
                g.result, g.hikaru_outcome, g.termination, g.opening_epd,
                g.opening_depth_ply, g.opening_role, g.moves_san, g.moves_uci,
                g.ply_count, g.pgn_raw,
                o.eco, o.family_en, o.family_es, o.opening_en, o.opening_es,
                o.variant_en, o.variant_es, o.subvariant_en, o.subvariant_es,
                o.full_name_en, o.full_name_es
            FROM video_appearances va
            JOIN episodes e ON e.video_id = va.video_id
            LEFT JOIN games g ON g.game_uid = va.game_uid
            LEFT JOIN openings o ON o.epd = g.opening_epd
            ORDER BY COALESCE(e.episode_number, 9999), e.published_at, va.appearance_order
            """
        ).fetchall()

        appearances: list[dict] = []
        pgn_chunks: list[str] = []

        # EPD index structures: epd -> { "a": set(appearance_id), "m": { san: { "u": uci, "n": count } } }
        epd_apps: dict[str, list[int]] = defaultdict(list)
        epd_moves: dict[str, dict[str, dict]] = defaultdict(dict)

        for r in app_rows:
            vid = r["video_id"]
            gs = r["game_start_sec"]
            ge = r["game_end_sec"]
            video_dur = (ge - gs) if (gs is not None and ge is not None and ge >= gs) else None
            yt_game = youtube_timestamp_url(vid, gs if gs is not None else 0)
            yt_intro = youtube_timestamp_url(vid, r["introduction_start_sec"])
            yt_analysis = youtube_timestamp_url(vid, r["analysis_start_sec"])

            item = {
                "appearance_id": r["appearance_id"],
                "video_id": vid,
                "episode_number": r["episode_number"],
                "episode_label": r["episode_label"] or f"#{r['episode_number'] or '?'}",
                "episode_title": r["episode_title"],
                "episode_published_at": r["episode_published_at"],
                "appearance_order": r["appearance_order"],
                "appearance_type": r["appearance_type"],
                "introduction_start_sec": r["introduction_start_sec"],
                "game_start_sec": gs,
                "first_move_sec": r["first_move_sec"],
                "game_end_sec": ge,
                "analysis_start_sec": r["analysis_start_sec"],
                "analysis_end_sec": r["analysis_end_sec"],
                "video_duration_sec": video_dur,
                "youtube_game_url": yt_game,
                "youtube_intro_url": yt_intro,
                "youtube_analysis_url": yt_analysis,
                "match_status": r["match_status"],
                "timestamp_status": r["timestamp_status"],
                "game_uid": r["game_uid"],
                "chesscom_url": r["source_url"],
                "played_at": r["played_at"],
                "time_class": r["time_class"],
                "time_control": r["time_control"],
                "hikaru_color": r["hikaru_color"] or r["observed_color"] or "unknown",
                "hikaru_elo": r["hikaru_elo"],
                "opponent_username": r["opponent_username"],
                "opponent_elo": r["opponent_elo"],
                "result": r["result"],
                "hikaru_outcome": r["hikaru_outcome"],
                "termination": r["termination"],
                "eco": r["eco"],
                "opening_epd": r["opening_epd"],
                "opening_depth_ply": r["opening_depth_ply"],
                "opening_role": r["opening_role"],
                "family_en": r["family_en"],
                "family_es": r["family_es"],
                "opening_en": r["opening_en"],
                "opening_es": r["opening_es"],
                "variant_en": r["variant_en"],
                "variant_es": r["variant_es"],
                "subvariant_en": r["subvariant_en"],
                "subvariant_es": r["subvariant_es"],
                "full_name_en": r["full_name_en"],
                "full_name_es": r["full_name_es"],
                "ply_count": r["ply_count"],
                "moves_san": r["moves_san"],
                "moves_uci": r["moves_uci"],
                "notes": r["notes"],
                "evidences": ev_map.get(r["appearance_id"], []),
            }
            appearances.append(item)

            # Export PGN for matched played appearances
            if r["pgn_raw"] and r["appearance_type"] == "played":
                pgn_str = build_pgn_with_slowkaru_headers(item, r["pgn_raw"])
                if pgn_str:
                    pgn_chunks.append(pgn_str)

            # Build canonical 4-field EPD index for played matched appearances (transposition-safe!)
            if r["appearance_type"] == "played" and r["moves_uci"]:
                board = chess.Board()
                seen_epds_in_app: set[str] = set()
                uci_moves = r["moves_uci"].split()
                for ply, uci in enumerate(uci_moves[:epd_max_ply]):
                    cur_epd = board.epd()  # 4-field canonical EPD (legal en-passant only)
                    try:
                        mv = chess.Move.from_uci(uci)
                        san = board.san(mv)
                    except ValueError:
                        break

                    if cur_epd not in seen_epds_in_app:
                        seen_epds_in_app.add(cur_epd)
                        epd_apps[cur_epd].append(r["appearance_id"])

                    mv_entry = epd_moves[cur_epd].get(san)
                    if mv_entry is None:
                        epd_moves[cur_epd][san] = {"u": uci, "n": 1}
                    else:
                        mv_entry["n"] += 1

                    board.push(mv)

                # Also index the final position up to epd_max_ply
                final_epd = board.epd()
                if final_epd not in seen_epds_in_app:
                    epd_apps[final_epd].append(r["appearance_id"])

        # 4. Compute aggregated statistics (strictly over played matched appearances)
        played_matched = [
            a for a in appearances if a["appearance_type"] == "played" and a["game_uid"] is not None
        ]

        white_openings = Counter()
        black_defenses = Counter()
        faced_openings = Counter()
        elo_buckets = Counter()
        band_families: dict[str, Counter] = defaultdict(Counter)
        family_meta: dict[str, dict] = {}

        for a in played_matched:
            fam_en = a["family_en"] or "Desconocida"
            fam_es = a["family_es"] or fam_en
            if fam_en not in family_meta:
                family_meta[fam_en] = {
                    "family_en": fam_en,
                    "family_es": fam_es,
                    "count": 0,
                    "ecos": set(),
                    "variants": set(),
                }
            family_meta[fam_en]["count"] += 1
            if a["eco"]:
                family_meta[fam_en]["ecos"].add(a["eco"])
            if a["variant_en"]:
                family_meta[fam_en]["variants"].add((a["variant_en"], a["variant_es"] or a["variant_en"]))

            key = (fam_en, fam_es)
            if a["opening_role"] == "hikaru_plays":
                if a["hikaru_color"] == "white":
                    white_openings[key] += 1
                elif a["hikaru_color"] == "black":
                    black_defenses[key] += 1
            elif a["opening_role"] == "hikaru_faces":
                faced_openings[key] += 1

            opp_elo = a["opponent_elo"]
            if opp_elo is not None:
                if opp_elo < 600:
                    elo_buckets["< 600"] += 1
                elif opp_elo < 800:
                    elo_buckets["600–799"] += 1
                elif opp_elo < 1000:
                    elo_buckets["800–999"] += 1
                elif opp_elo < 1200:
                    elo_buckets["1000–1199"] += 1
                elif opp_elo < 1400:
                    elo_buckets["1200–1399"] += 1
                elif opp_elo < 1600:
                    elo_buckets["1400–1599"] += 1
                elif opp_elo < 1800:
                    elo_buckets["1600–1799"] += 1
                elif opp_elo < 2000:
                    elo_buckets["1800–1999"] += 1
                else:
                    elo_buckets["2000+"] += 1

            ep_num = a["episode_number"] or 0
            if ep_num <= 20:
                band = "Ep. #1–#20 (500–1000)"
            elif ep_num <= 45:
                band = "Ep. #21–#45 (1000–1900)"
            else:
                band = "Ep. #46–#66 (1900–2300+)"
            band_families[band][fam_es] += 1

        elo_order = ["< 600", "600–799", "800–999", "1000–1199", "1200–1399", "1400–1599", "1600–1799", "1800–1999", "2000+"]
        open_issues_count = conn.execute("SELECT COUNT(*) FROM issues WHERE resolved = 0").fetchone()[0]
        open_issues_by_cat = dict(
            conn.execute("SELECT category, COUNT(*) FROM issues WHERE resolved = 0 GROUP BY category").fetchall()
        )

        coverage_summary = {
            "episodes_total": len(episodes),
            "episodes_audited": sum(1 for e in episodes if e["processing_status"] == "audited"),
            "episodes_verified": sum(1 for e in episodes if e["verification_status"] == "verified"),
            "appearances_total": len(appearances),
            "appearances_played": sum(1 for a in appearances if a["appearance_type"] == "played"),
            "appearances_played_matched": len(played_matched),
            "appearances_third_party": sum(1 for a in appearances if a["appearance_type"] == "third_party_example"),
            "appearances_hypothetical": sum(1 for a in appearances if a["appearance_type"] == "hypothetical"),
            "appearances_aborted": sum(1 for a in appearances if a["appearance_type"] == "aborted"),
            "appearances_by_match_status": dict(Counter(a["match_status"] for a in appearances)),
            "appearances_by_timestamp_status": dict(Counter(a["timestamp_status"] for a in appearances)),
            "games_total_chesscom": audit_report["games_total_chesscom"] if audit_report else conn.execute("SELECT COUNT(*) FROM games WHERE source='chesscom'").fetchone()[0],
            "games_unique_matched_in_videos": len({a["game_uid"] for a in appearances if a["game_uid"]}),
            "games_unused_excluded_from_catalog": audit_report["games_unused_total"] if audit_report else 0,
            "epd_positions_indexed": len(epd_apps),
            "open_issues_count": open_issues_count,
            "open_issues_by_category": open_issues_by_cat,
        }

        stats = {
            "top_hikaru_white_openings": [
                {"family_en": k[0], "family_es": k[1], "count": c}
                for k, c in white_openings.most_common(12)
            ],
            "top_hikaru_black_defenses": [
                {"family_en": k[0], "family_es": k[1], "count": c}
                for k, c in black_defenses.most_common(12)
            ],
            "top_opponent_openings_faced": [
                {"family_en": k[0], "family_es": k[1], "count": c}
                for k, c in faced_openings.most_common(12)
            ],
            "elo_distribution": [{"bucket": b, "count": elo_buckets.get(b, 0)} for b in elo_order],
            "evolution_by_band": [
                {
                    "band": band,
                    "top_families": [{"family_es": f, "count": c} for f, c in band_families[band].most_common(6)],
                }
                for band in ("Ep. #1–#20 (500–1000)", "Ep. #21–#45 (1000–1900)", "Ep. #46–#66 (1900–2300+)")
            ],
            "families_catalog": sorted(
                [
                    {
                        "family_en": m["family_en"],
                        "family_es": m["family_es"],
                        "count": m["count"],
                        "ecos": sorted(m["ecos"]),
                        "variants": sorted(
                            [{"variant_en": ve, "variant_es": vs} for ve, vs in m["variants"]],
                            key=lambda x: x["variant_es"],
                        ),
                    }
                    for m in family_meta.values()
                ],
                key=lambda x: (-x["count"], x["family_es"]),
            ),
        }

        generated_at = datetime.now(timezone.utc).isoformat()
        catalog = {
            "generated_at": generated_at,
            "coverage": coverage_summary,
            "stats": stats,
            "episodes": episodes,
            "appearances": appearances,
        }

        # Write catalog.json
        (out_dir / "catalog.json").write_text(
            json.dumps(catalog, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )

        # Write epd_index.json
        epd_payload = {
            epd: {
                "a": app_ids,
                "m": dict(sorted(epd_moves.get(epd, {}).items(), key=lambda kv: -kv[1]["n"])),
            }
            for epd, app_ids in epd_apps.items()
        }
        (out_dir / "epd_index.json").write_text(
            json.dumps(epd_payload, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )

        # Write slowkaru_all.json (human-friendly downloadable JSON)
        (out_dir / "slowkaru_all.json").write_text(
            json.dumps(
                {
                    "generated_at": generated_at,
                    "coverage": coverage_summary,
                    "appearances": appearances,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

        # Write slowkaru_all.csv (UTF-8 with BOM for Excel)
        csv_fields = [
            "appearance_id", "episode_number", "episode_label", "video_id", "episode_title",
            "episode_published_at", "appearance_order", "appearance_type",
            "game_start_sec", "game_start_mmss", "first_move_sec", "game_end_sec",
            "analysis_start_sec", "video_duration_sec",
            "youtube_game_url", "youtube_analysis_url", "chesscom_url",
            "hikaru_color", "hikaru_elo", "opponent_username", "opponent_elo",
            "result", "hikaru_outcome", "time_control", "played_at",
            "eco", "family_es", "family_en", "variant_es", "variant_en",
            "full_name_es", "full_name_en", "opening_role", "opening_depth_ply",
            "match_status", "timestamp_status", "ply_count", "moves_san",
        ]
        with (out_dir / "slowkaru_all.csv").open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=csv_fields)
            writer.writeheader()
            for a in appearances:
                row = {k: a.get(k, "") for k in csv_fields}
                row["game_start_mmss"] = fmt_timestamp(a.get("game_start_sec"))
                writer.writerow(row)

        # Write slowkaru_all.pgn
        (out_dir / "slowkaru_all.pgn").write_text("\n\n".join(pgn_chunks) + "\n", encoding="utf-8")

        # Write consistent SQLite backup copy
        backup_path = out_dir / "slowkaru.db"
        if backup_path.exists():
            backup_path.unlink()
        dst_conn = sqlite3.connect(backup_path)
        try:
            conn.backup(dst_conn)
        finally:
            dst_conn.close()

        sizes = {
            p.name: p.stat().st_size
            for p in sorted(out_dir.iterdir())
            if p.is_file()
        }
        return {
            "generated_at": generated_at,
            "coverage": coverage_summary,
            "files_bytes": sizes,
            "pgn_games_exported": len(pgn_chunks),
        }
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Export Slowkaru SQLite database to static web assets.")
    parser.add_argument("--db", type=Path, default=DB_PATH)
    parser.add_argument("--out", type=Path, default=OUT_DIR)
    parser.add_argument("--epd-max-ply", type=int, default=40)
    args = parser.parse_args()

    res = export_all(db_path=args.db, out_dir=args.out, epd_max_ply=args.epd_max_ply)
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
