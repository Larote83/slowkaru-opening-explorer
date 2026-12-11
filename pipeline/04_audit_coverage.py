"""Comprehensive automated coverage audit for Slowkaru Opening Explorer (Phase 3).

Checks every episode and every game in data/slowkaru.db and logs structured issues:
1. Long unmapped video gaps (> 240s without any assigned game or analysis).
2. Timestamp overlaps or non-sequential appearance_order values.
3. Video appearances without a Chess.com game_uid (`not_found` — preserved, never deleted).
4. Duplicate `game_uid` assignments across played appearances (error vs real review reuse).
5. Unused Chess.com `ch355isgrt` games that do not appear in any Slowkaru episode.
6. Opening classification completeness (`family`, `opening`, `variant`, `eco`, `ply_depth`, `role`).

Marks audited episodes cleanly without EVER auto-promoting ambiguous/unverified items to `verified`.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from collections import defaultdict
from pathlib import Path

DB_PATH = Path("data/slowkaru.db")

AUDIT_CATEGORIES = (
    "audit_long_gap",
    "audit_overlap",
    "audit_order_jump",
    "audit_timestamp",
    "audit_not_found_game",
    "audit_duplicate_game_uid",
    "audit_zero_appearances",
    "audit_opening_incomplete",
)


TIMESTAMP_FIELDS = (
    "introduction_start_sec", "game_start_sec", "first_move_sec",
    "game_end_sec", "analysis_start_sec", "analysis_end_sec",
)
END_FIELDS = {"game_end_sec", "analysis_end_sec"}


def timestamp_problems(appearance: sqlite3.Row, duration: int) -> list[str]:
    """Describe marks outside the video or earlier than the previous known mark."""
    problems = []
    previous_field = None
    previous_stamp = None
    for field in TIMESTAMP_FIELDS:
        stamp = appearance[field]
        if stamp is None:
            continue
        if stamp < 0 or (duration > 0 and (stamp > duration or (stamp == duration and field not in END_FIELDS))):
            problems.append(f"{field}={stamp}s fuera del vídeo ({duration}s)")
        if previous_stamp is not None and stamp < previous_stamp:
            problems.append(f"{field}={stamp}s anterior a {previous_field}={previous_stamp}s")
        previous_field, previous_stamp = field, stamp
    return problems


def fmt_mmss(sec: int | None) -> str:
    if sec is None:
        return "--:--"
    m, s = divmod(int(sec), 60)
    return f"{m:02d}:{s:02d}"


def run_audit(db_path: Path = DB_PATH, gap_threshold_sec: int = 240, mark_audited: bool = True) -> dict:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")

    cur_job = conn.execute(
        "INSERT INTO processing_jobs (stage, target, status) VALUES ('audit_coverage', 'all_episodes', 'running')"
    )
    job_id = cur_job.lastrowid
    conn.commit()

    try:
        # Clear previous unresolved automated audit issues so re-runs are 100% idempotent
        placeholders = ",".join("?" for _ in AUDIT_CATEGORIES)
        conn.execute(f"DELETE FROM issues WHERE category IN ({placeholders})", AUDIT_CATEGORIES)
        conn.commit()

        episodes = conn.execute(
            """
            SELECT video_id, episode_number, episode_label, title, published_at,
                   duration_sec, processing_status, verification_status, has_subtitles
            FROM episodes
            ORDER BY COALESCE(episode_number, 9999), published_at, video_id
            """
        ).fetchall()

        appearances = conn.execute(
            """
            SELECT va.*, e.episode_number, e.episode_label, e.title AS ep_title, e.duration_sec
            FROM video_appearances va
            JOIN episodes e ON e.video_id = va.video_id
            ORDER BY COALESCE(e.episode_number, 9999), va.appearance_order
            """
        ).fetchall()

        apps_by_vid: dict[str, list[sqlite3.Row]] = defaultdict(list)
        apps_by_game_uid: dict[str, list[sqlite3.Row]] = defaultdict(list)
        for a in appearances:
            apps_by_vid[a["video_id"]].append(a)
            if a["game_uid"]:
                apps_by_game_uid[a["game_uid"]].append(a)

        gap_issues = []
        overlap_issues = []
        order_issues = []
        timestamp_issues = []
        not_found_issues = []
        dup_uid_issues = []
        zero_app_episodes = []

        # 1-3. Per-episode timeline, order, overlap, gap, and not_found audit
        for ep in episodes:
            vid = ep["video_id"]
            lbl = ep["episode_label"] or vid
            dur = ep["duration_sec"] or 0
            ep_apps = apps_by_vid.get(vid, [])

            if not ep_apps:
                zero_app_episodes.append(lbl)
                conn.execute(
                    """
                    INSERT INTO issues (video_id, severity, category, description)
                    VALUES (?, 'blocker', 'audit_zero_appearances', ?)
                    """,
                    (vid, f"Episodio {lbl} ({vid}) tiene 0 apariciones detectadas en video_appearances."),
                )
                continue

            # Check sequential appearance_order (1, 2, 3, ...)
            expected_orders = list(range(1, len(ep_apps) + 1))
            actual_orders = [a["appearance_order"] for a in ep_apps]
            if actual_orders != expected_orders:
                msg = f"Saltos en appearance_order en {lbl}: {actual_orders} (esperado {expected_orders})."
                order_issues.append(msg)
                conn.execute(
                    "INSERT INTO issues (video_id, severity, category, description) VALUES (?, 'warning', 'audit_order_jump', ?)",
                    (vid, msg),
                )

            # Build covered intervals [start, end] including analysis
            intervals: list[tuple[int, int, sqlite3.Row]] = []
            for a in ep_apps:
                problems = timestamp_problems(a, dur)
                if problems:
                    msg = f"{lbl} #{a['appearance_order']} · " + " / ".join(problems)
                    timestamp_issues.append(msg)
                    conn.execute(
                        """
                        INSERT INTO issues (video_id, appearance_id, severity, category, description)
                        VALUES (?, ?, 'warning', 'audit_timestamp', ?)
                        """,
                        (vid, a["appearance_id"], msg),
                    )
                st = a["introduction_start_sec"] if a["introduction_start_sec"] is not None else a["game_start_sec"]
                if st is None:
                    st = 0
                en_candidates = [
                    x
                    for x in (a["analysis_end_sec"], a["game_end_sec"], a["first_move_sec"], a["game_start_sec"])
                    if x is not None
                ]
                en = max(en_candidates) if en_candidates else st
                intervals.append((st, en, a))

                # Flag played/third_party appearances without game_uid
                if a["game_uid"] is None and a["appearance_type"] in ("played", "third_party_example"):
                    sev = "warning" if a["appearance_type"] == "played" else "info"
                    msg = (
                        f"{lbl} #{a['appearance_order']} ({a['appearance_type']}, {fmt_mmss(a['game_start_sec'])}–{fmt_mmss(a['game_end_sec'])}, "
                        f"color={a['observed_color']}): sin game_uid en ch355isgrt (match_status={a['match_status']})."
                    )
                    not_found_issues.append((lbl, a["appearance_id"], a["appearance_type"], msg))
                    conn.execute(
                        """
                        INSERT INTO issues (video_id, appearance_id, severity, category, description)
                        VALUES (?, ?, ?, 'audit_not_found_game', ?)
                        """,
                        (vid, a["appearance_id"], sev, msg),
                    )
                    # Enforce match_status = 'not_found' if game_uid is None and status wasn't already conflict/not_found/pending_review
                    if a["match_status"] in ("verified", "high_confidence_unverified_ts"):
                        conn.execute(
                            "UPDATE video_appearances SET match_status = 'not_found' WHERE appearance_id = ?",
                            (a["appearance_id"],),
                        )

            intervals.sort(key=lambda t: (t[0], t[1]))

            # Check initial gap from 0s to first appearance
            if intervals and intervals[0][0] > gap_threshold_sec:
                gap_len = intervals[0][0]
                msg = f"Hueco inicial largo en {lbl}: 00:00–{fmt_mmss(gap_len)} ({gap_len}s > {gap_threshold_sec}s) sin partida/análisis."
                gap_issues.append((lbl, gap_len, msg))
                conn.execute(
                    "INSERT INTO issues (video_id, severity, category, description) VALUES (?, 'warning', 'audit_long_gap', ?)",
                    (vid, msg),
                )

            # Check overlaps and internal gaps
            prev_st, prev_en, prev_a = intervals[0]
            for st, en, a in intervals[1:]:
                if st < prev_en - 5:
                    overlap_sec = prev_en - st
                    msg = (
                        f"Solapamiento de {overlap_sec}s en {lbl} entre #{prev_a['appearance_order']} "
                        f"({fmt_mmss(prev_st)}–{fmt_mmss(prev_en)}) y #{a['appearance_order']} ({fmt_mmss(st)}–{fmt_mmss(en)})."
                    )
                    overlap_issues.append((lbl, overlap_sec, msg))
                    conn.execute(
                        """
                        INSERT INTO issues (video_id, appearance_id, severity, category, description)
                        VALUES (?, ?, 'warning', 'audit_overlap', ?)
                        """,
                        (vid, a["appearance_id"], msg),
                    )
                elif st - prev_en > gap_threshold_sec:
                    gap_len = st - prev_en
                    msg = (
                        f"Hueco intermedio largo en {lbl}: {fmt_mmss(prev_en)}–{fmt_mmss(st)} ({gap_len}s > {gap_threshold_sec}s) "
                        f"entre #{prev_a['appearance_order']} y #{a['appearance_order']}."
                    )
                    gap_issues.append((lbl, gap_len, msg))
                    conn.execute(
                        "INSERT INTO issues (video_id, severity, category, description) VALUES (?, 'warning', 'audit_long_gap', ?)",
                        (vid, msg),
                    )
                if en > prev_en:
                    prev_st, prev_en, prev_a = st, en, a

            # Check trailing gap from last appearance to end of video
            if dur > 0 and dur - prev_en > gap_threshold_sec:
                gap_len = dur - prev_en
                msg = (
                    f"Hueco final largo en {lbl}: {fmt_mmss(prev_en)}–{fmt_mmss(dur)} ({gap_len}s > {gap_threshold_sec}s) "
                    f"tras #{prev_a['appearance_order']}."
                )
                gap_issues.append((lbl, gap_len, msg))
                conn.execute(
                    "INSERT INTO issues (video_id, severity, category, description) VALUES (?, 'warning', 'audit_long_gap', ?)",
                    (vid, msg),
                )

            if mark_audited and ep["processing_status"] == "matched":
                conn.execute(
                    "UPDATE episodes SET processing_status = 'audited', updated_at = datetime('now') WHERE video_id = ?",
                    (vid,),
                )

        # 4. Duplicate game_uid check across appearances
        for guid, rows in apps_by_game_uid.items():
            if len(rows) > 1:
                locs = ", ".join(
                    f"{r['episode_label']}#{r['appearance_order']}({r['appearance_type']}@{fmt_mmss(r['game_start_sec'])})"
                    for r in rows
                )
                played_rows = [r for r in rows if r["appearance_type"] == "played"]
                sev = "blocker" if len(played_rows) > 1 else "info"
                msg = f"game_uid duplicado {guid} en {len(rows)} apariciones: {locs}"
                dup_uid_issues.append((guid, sev, msg))
                conn.execute(
                    """
                    INSERT INTO issues (video_id, appearance_id, severity, category, description)
                    VALUES (?, ?, ?, 'audit_duplicate_game_uid', ?)
                    """,
                    (rows[0]["video_id"], rows[0]["appearance_id"], sev, msg),
                )

        # 5. Unused ch355isgrt games (remain in `games`, NEVER added to `video_appearances`)
        unused_games = conn.execute(
            """
            SELECT g.game_uid, g.played_at, g.hikaru_color, g.hikaru_elo, g.opponent_elo, g.hikaru_outcome
            FROM games g
            LEFT JOIN video_appearances va ON va.game_uid = g.game_uid
            WHERE g.source = 'chesscom' AND va.appearance_id IS NULL
            ORDER BY g.played_at ASC
            """
        ).fetchall()

        unused_pre_series = [g for g in unused_games if (g["played_at"] or "") < "2025-04-03"]
        unused_in_series_period = [g for g in unused_games if (g["played_at"] or "") >= "2025-04-03"]

        # 6. Opening classification completeness check across all games with PGN
        incomplete_openings = conn.execute(
            """
            SELECT g.game_uid, g.opening_epd, g.opening_depth_ply, g.opening_role,
                   o.eco, o.family_en, o.opening_en, o.full_name_en, o.full_name_es
            FROM games g
            LEFT JOIN openings o ON o.epd = g.opening_epd
            WHERE g.opening_epd IS NULL
               OR g.opening_depth_ply IS NULL
               OR g.opening_role IS NULL
               OR o.eco IS NULL
               OR o.family_en IS NULL
               OR o.opening_en IS NULL
               OR o.full_name_en IS NULL
               OR o.full_name_es IS NULL
            """
        ).fetchall()
        for inc in incomplete_openings:
            conn.execute(
                "INSERT INTO issues (severity, category, description) VALUES ('warning', 'audit_opening_incomplete', ?)",
                (f"Clasificación de apertura incompleta en {inc['game_uid']}",),
            )

        # Summary metrics
        by_type = dict(
            conn.execute("SELECT appearance_type, COUNT(*) FROM video_appearances GROUP BY 1").fetchall()
        )
        by_match_status = dict(
            conn.execute("SELECT match_status, COUNT(*) FROM video_appearances GROUP BY 1").fetchall()
        )
        by_ts_status = dict(
            conn.execute("SELECT timestamp_status, COUNT(*) FROM video_appearances GROUP BY 1").fetchall()
        )
        ep_status = dict(
            conn.execute("SELECT processing_status, COUNT(*) FROM episodes GROUP BY 1").fetchall()
        )
        ep_verif = dict(
            conn.execute("SELECT verification_status, COUNT(*) FROM episodes GROUP BY 1").fetchall()
        )
        total_games = conn.execute("SELECT COUNT(*) FROM games WHERE source = 'chesscom'").fetchone()[0]
        unique_matched_games = conn.execute(
            "SELECT COUNT(DISTINCT game_uid) FROM video_appearances WHERE game_uid IS NOT NULL"
        ).fetchone()[0]
        total_apps = conn.execute("SELECT COUNT(*) FROM video_appearances").fetchone()[0]
        matched_apps = conn.execute(
            "SELECT COUNT(*) FROM video_appearances WHERE game_uid IS NOT NULL"
        ).fetchone()[0]
        evidences_total = conn.execute("SELECT COUNT(*) FROM verification_evidence").fetchone()[0]

        report = {
            "episodes_total": len(episodes),
            "episodes_by_processing_status": ep_status,
            "episodes_by_verification_status": ep_verif,
            "appearances_total": total_apps,
            "appearances_matched_chesscom": matched_apps,
            "appearances_without_game_uid": total_apps - matched_apps,
            "appearances_by_type": by_type,
            "appearances_by_match_status": by_match_status,
            "appearances_by_timestamp_status": by_ts_status,
            "games_total_chesscom": total_games,
            "games_unique_matched_in_videos": unique_matched_games,
            "games_unused_total": len(unused_games),
            "games_unused_pre_series": len(unused_pre_series),
            "games_unused_in_series_period": len(unused_in_series_period),
            "evidences_total": evidences_total,
            "audit_counts": {
                "zero_appearance_episodes": len(zero_app_episodes),
                "long_gaps_gt_240s": len(gap_issues),
                "overlaps": len(overlap_issues),
                "order_jumps": len(order_issues),
                "invalid_timestamps": len(timestamp_issues),
                "not_found_or_third_party_no_uid": len(not_found_issues),
                "duplicate_game_uids": len(dup_uid_issues),
                "incomplete_openings": len(incomplete_openings),
            },
            "zero_app_episodes": zero_app_episodes,
            "duplicate_game_uids": dup_uid_issues,
            "long_gaps": gap_issues,
            "overlaps": overlap_issues,
            "timestamp_issues": timestamp_issues,
            "not_found_details": not_found_issues,
            "unused_in_series_period": [dict(g) for g in unused_in_series_period],
        }

        conn.execute(
            "UPDATE processing_jobs SET status = 'ok', finished_at = datetime('now'), message = ? WHERE job_id = ?",
            (json.dumps(report["audit_counts"], ensure_ascii=False), job_id),
        )
        conn.commit()
        return report
    except Exception as exc:
        conn.execute(
            "UPDATE processing_jobs SET status = 'failed', finished_at = datetime('now'), message = ? WHERE job_id = ?",
            (str(exc), job_id),
        )
        conn.commit()
        raise
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit Slowkaru episode coverage and data quality.")
    parser.add_argument("--gap-sec", type=int, default=240, help="Flag gaps longer than this many seconds.")
    parser.add_argument("--no-mark-audited", action="store_true", help="Do not transition matched episodes to audited.")
    args = parser.parse_args()

    report = run_audit(gap_threshold_sec=args.gap_sec, mark_audited=not args.no_mark_audited)
    print(json.dumps(
        {k: v for k, v in report.items() if k not in ("long_gaps", "overlaps", "not_found_details", "unused_in_series_period")},
        ensure_ascii=False,
        indent=2,
    ))


if __name__ == "__main__":
    main()
