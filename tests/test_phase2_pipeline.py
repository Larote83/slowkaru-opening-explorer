"""Automated tests for Phase 2: CV board tracker, hybrid matcher, and FastAPI review server."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import chess
import numpy as np
import pytest

from pipeline import review_server
from pipeline.cv_board_tracker import (
    INIT_BLACK_MASK,
    INIT_WHITE_MASK,
    check_initial_position,
    classify_board_occupancy,
    detect_board_grid,
    mask_hamming,
    screen_to_chess_masks,
)


def make_synthetic_board_frame(
    width: int = 854,
    height: int = 480,
    x0: int = 120,
    y0: int = 40,
    sq: int = 48,
    orientation: str = "white",
    board: chess.Board | None = None,
    add_arrow: bool = False,
) -> np.ndarray:
    """Render a clean synthetic Chess.com-style frame for deterministic CV unit tests."""
    frame = np.full((height, width, 3), (38, 41, 45), dtype=np.uint8)  # dark UI background (BGR)
    light_bgr = (210, 238, 238)  # #eeeed2
    dark_bgr = (86, 150, 118)    # #769656

    b = board or chess.Board()
    for r in range(8):
        for c in range(8):
            x1, y1 = x0 + c * sq, y0 + r * sq
            x2, y2 = x1 + sq, y1 + sq
            ix1, iy1 = max(0, x1), max(0, y1)
            ix2, iy2 = min(width, x2), min(height, y2)
            if ix2 <= ix1 or iy2 <= iy1:
                continue
            color = light_bgr if (r + c) % 2 == 0 else dark_bgr
            frame[iy1:iy2, ix1:ix2] = color

            # Determine chess square
            chess_sq = (7 - r) * 8 + c if orientation == "white" else r * 8 + (7 - c)
            piece = b.piece_at(chess_sq)
            if piece is not None:
                cx = x1 + sq // 2
                cy = y1 + sq // 2
                rad = int(sq * 0.30)
                if 0 <= cx < width and 0 <= cy < height:
                    import cv2

                    fill = (248, 248, 248) if piece.color == chess.WHITE else (35, 35, 35)
                    outline = (30, 30, 30) if piece.color == chess.WHITE else (20, 20, 20)
                    cv2.circle(frame, (cx, cy), rad, fill, -1)
                    cv2.circle(frame, (cx, cy), rad, outline, 2)

    if add_arrow:
        import cv2

        # Draw saturated red/orange annotation arrow across empty squares e3 -> e5
        p1 = (x0 + int(4.5 * sq), y0 + int(5.5 * sq))
        p2 = (x0 + int(4.5 * sq), y0 + int(3.5 * sq))
        cv2.arrowedLine(frame, p1, p2, (20, 110, 245), 6, tipLength=0.25)

    return frame


def test_detect_board_grid_normal_and_shifted_and_clipped():
    # Normal centered layout
    f1 = make_synthetic_board_frame(x0=120, y0=40, sq=48, orientation="white")
    g1 = detect_board_grid(f1)
    assert g1 is not None
    assert abs(g1.x0 - 120) <= 2.0
    assert abs(g1.y0 - 40) <= 2.0
    assert abs(g1.sq - 48) <= 1.5
    assert not g1.clipped_edges

    # Shifted & smaller board (simulating Ep. #38 with ads)
    f2 = make_synthetic_board_frame(x0=42, y0=74, sq=40, orientation="black")
    g2 = detect_board_grid(f2)
    assert g2 is not None
    assert abs(g2.x0 - 42) <= 2.0
    assert abs(g2.y0 - 74) <= 2.0
    assert abs(g2.sq - 40) <= 1.5

    # Slightly clipped top/left edge (simulating Ep. #23)
    f3 = make_synthetic_board_frame(x0=-12, y0=-10, sq=50, orientation="white")
    g3 = detect_board_grid(f3)
    assert g3 is not None
    assert abs(g3.sq - 50) <= 1.5
    assert "left" in g3.clipped_edges or "top" in g3.clipped_edges


def test_occupancy_classification_ignores_arrows_and_detects_orientation():
    for orient in ("white", "black"):
        b = chess.Board()
        f = make_synthetic_board_frame(orientation=orient, board=b, add_arrow=True)
        g = detect_board_grid(f)
        assert g is not None
        sw, sb, cnt = classify_board_occupancy(f, g)
        det_orient, err = check_initial_position(sw, sb)
        assert det_orient == orient
        assert err <= 1, f"Expected initial position hamming <=1, got {err} (cnt={cnt})"

        # Play e4 e5 Nf3 Nc6 and verify exact bitboard recovery
        for san in ("e4", "e5", "Nf3", "Nc6"):
            b.push_san(san)
        f2 = make_synthetic_board_frame(orientation=orient, board=b, add_arrow=True)
        sw2, sb2, _ = classify_board_occupancy(f2, g)
        cw2, cb2 = screen_to_chess_masks(sw2, sb2, orient)
        exp_w = int(b.occupied_co[chess.WHITE])
        exp_b = int(b.occupied_co[chess.BLACK])
        assert mask_hamming(cw2, cb2, exp_w, exp_b) <= 1


def test_review_server_endpoints_and_persistence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    # Create an isolated temporary copy of the schema to test review_server CRUD without touching prod DB
    test_db = tmp_path / "test_review.db"
    schema_sql = Path("db/schema.sql").read_text(encoding="utf-8")
    conn = sqlite3.connect(test_db)
    conn.executescript(schema_sql)
    conn.execute(
        """
        INSERT INTO episodes (video_id, episode_number, episode_label, in_official_playlist, title, url, published_at, duration_sec)
        VALUES ('vid_test_1', 1, '#1', 1, 'Test Episode 1', 'https://youtube.com/watch?v=vid_test_1', '2025-04-06', 1200)
        """
    )
    conn.execute(
        """
        INSERT INTO games (
            game_uid, source, source_account, source_url, played_at, time_class, time_control,
            white_username, black_username, white_elo, black_elo, hikaru_color, hikaru_elo,
            opponent_username, opponent_elo, result, hikaru_outcome, moves_san, moves_uci,
            ply_count, pgn_raw, moves_hash
        ) VALUES (
            'chesscom:test-1', 'chesscom', 'ch355isgrt', 'https://chess.com/game/1', '2025-04-03T12:00:00+00:00',
            'rapid', '600', 'ch355isgrt', 'opp1', 500, 500, 'white', 500, 'opp1', 500,
            '1-0', 'win', 'e4 e5 Nf3 Nc6', 'e2e4 e7e5 g1f3 b8c6', 4, '[Event "Test"] 1. e4 e5 2. Nf3 Nc6 1-0', 'hash1'
        )
        """
    )
    conn.commit()
    conn.close()

    monkeypatch.setattr(review_server, "DB_PATH", test_db)

    # Index HTML renders
    r_home = review_server.index()
    assert r_home.status_code == 200
    assert "Revisión Manual Asistida" in r_home.body.decode("utf-8")

    # Episodes & candidate games query
    eps = review_server.list_episodes()
    assert len(eps) == 1 and eps[0]["video_id"] == "vid_test_1"
    cands = review_server.search_candidate_games(color="white", before_date="2025-04-06", q=None, min_elo=None, max_elo=None, limit=10)
    assert len(cands) == 1 and cands[0]["game_uid"] == "chesscom:test-1"

    # Create appearance
    r_create = review_server.create_appearance(
        "vid_test_1",
        review_server.NewAppearanceCreate(
            appearance_order=1,
            appearance_type="played",
            game_start_sec=42,
            observed_color="white",
        ),
    )
    app_id = r_create["appearance_id"]

    # Review & verify appearance
    r_rev = review_server.save_appearance_review(
        app_id,
        review_server.AppearanceUpdate(
            game_uid="chesscom:test-1",
            appearance_type="played",
            introduction_start_sec=30,
            game_start_sec=43,
            first_move_sec=46,
            game_end_sec=300,
            analysis_start_sec=310,
            analysis_end_sec=400,
            match_status="verified",
            timestamp_status="verified_exact",
            notes="Confirmed manually",
        ),
    )
    assert r_rev["match_status"] == "verified"

    # Confirm persisted in SQLite with manual_human_check evidence
    items = review_server.list_appearances(status=None, video_id="vid_test_1")
    assert len(items) == 1
    assert items[0]["game_start_sec"] == 43
    assert items[0]["match_status"] == "verified"
    assert items[0]["timestamp_status"] == "verified_exact"
    assert any(ev["evidence_type"] == "manual_human_check" for ev in items[0]["evidences"])


def test_pilot_8_episodes_db_invariants_and_lichess_corroboration():
    """Verify real pilot outputs in data/slowkaru.db against Lichess ground truth and quality rules."""
    db = Path("data/slowkaru.db")
    if not db.exists():
        pytest.skip("Production DB not initialized")

    from tests.test_lichess_validation import load_lichess_study_games

    conn = sqlite3.connect(db)
    try:
        # Strict rule: no ASR-only match may ever be marked verified or verified_exact
        bad_asr = conn.execute(
            """
            SELECT COUNT(*) FROM video_appearances
            WHERE timestamp_status = 'estimated_asr' AND match_status = 'verified'
            """
        ).fetchone()[0]
        assert bad_asr == 0, "ASR-only appearances must never be marked verified"

        # Every matched appearance must have at least one verification_evidence record
        missing_ev = conn.execute(
            """
            SELECT va.appearance_id FROM video_appearances va
            LEFT JOIN verification_evidence ve ON ve.appearance_id = va.appearance_id
            WHERE va.game_uid IS NOT NULL AND ve.evidence_id IS NULL
            """
        ).fetchall()
        assert not missing_ev, f"Appearances missing verification_evidence: {missing_ev}"

        # Pilot Ep #1-#4 must cover 100% (10/10) of Lichess study games for Episodes 1..4
        study_1_4 = [g for g in load_lichess_study_games() if g["episode_number"] in (1, 2, 3, 4)]
        assert len(study_1_4) == 10
        matched_hashes = {
            r[0]
            for r in conn.execute(
                """
                SELECT g.moves_hash
                FROM video_appearances va
                JOIN games g ON g.game_uid = va.game_uid
                JOIN episodes e ON e.video_id = va.video_id
                WHERE e.episode_number IN (1, 2, 3, 4) AND va.appearance_type = 'played'
                """
            )
        }
        for sg in study_1_4:
            assert sg["moves_hash"] in matched_hashes, f"Lichess pilot game missing from CV matches: {sg['event']}"

        # Anomalous pilot episodes checks:
        # Ep #7 must detect third_party_example (Phil Gordon) + 3 played games
        ep7_types = [
            r[0]
            for r in conn.execute(
                "SELECT appearance_type FROM video_appearances WHERE video_id = 'BrP9zrrBoog'"
            )
        ]
        assert "third_party_example" in ep7_types
        ep7_matched = conn.execute(
            "SELECT COUNT(*) FROM video_appearances WHERE video_id = 'BrP9zrrBoog' AND game_uid IS NOT NULL"
        ).fetchone()[0]
        assert ep7_matched == 3

        # Ep #23 (cropped board) must match all 3 played games
        ep23_matched = conn.execute(
            "SELECT COUNT(*) FROM video_appearances WHERE video_id = 'B61FrXEIpI0' AND game_uid IS NOT NULL"
        ).fetchone()[0]
        assert ep23_matched == 3

        # Ep #38 (ads/interface change) must match all 4 played games
        ep38_matched = conn.execute(
            "SELECT COUNT(*) FROM video_appearances WHERE video_id = 'UfWEoBXjS_c' AND game_uid IS NOT NULL"
        ).fetchone()[0]
        assert ep38_matched == 4

        # Ep #66 (latest, no subs/chapters) must match both played games
        ep66_rows = conn.execute(
            "SELECT game_start_sec, game_uid FROM video_appearances WHERE video_id = 'YeXr6zQHF-E' AND game_uid IS NOT NULL ORDER BY appearance_order"
        ).fetchall()
        assert len(ep66_rows) == 2
        assert ep66_rows[0][0] < 100 and ep66_rows[1][0] < 1200
    finally:
        conn.close()


@pytest.mark.parametrize("new_episode", [False, True])
def test_phase3_full_series_audit_and_opening_completeness(tmp_path, new_episode):
    """Audit a disposable snapshot, including a newly matched episode."""
    source = Path("data/slowkaru.db").resolve()
    if not source.exists():
        pytest.skip("Production DB not initialized")

    import importlib.util

    spec = importlib.util.spec_from_file_location("a04", "pipeline/04_audit_coverage.py")
    a04 = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(a04)

    db = tmp_path / "audit.db"
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as original:
        with closing(sqlite3.connect(db)) as snapshot:
            original.backup(snapshot)
            if new_episode:
                snapshot.execute(
                    """
                    INSERT INTO episodes (video_id, episode_label, title, url, duration_sec, processing_status)
                    VALUES ('test-new-ep', '#nuevo', 'Episodio de prueba', 'https://example.test/', 10, 'matched')
                    """
                )
                snapshot.execute(
                    """
                    INSERT INTO video_appearances (video_id, appearance_order, appearance_type, game_start_sec, game_end_sec)
                    VALUES ('test-new-ep', 1, 'aborted', 0, 10)
                    """
                )
                snapshot.commit()
            expected_total = snapshot.execute("SELECT COUNT(*) FROM episodes").fetchone()[0]
            expected_audited = snapshot.execute(
                "SELECT COUNT(*) FROM episodes WHERE processing_status IN ('audited', 'matched')"
            ).fetchone()[0]
            if new_episode:
                snapshot.execute(
                    "UPDATE video_appearances SET first_move_sec = 10, analysis_start_sec = 8 WHERE video_id = 'test-new-ep'"
                )
                snapshot.commit()

    report = a04.run_audit(db_path=db)
    assert report["episodes_total"] == expected_total
    assert report["episodes_by_processing_status"].get("audited", 0) == expected_audited
    assert report["audit_counts"]["zero_appearance_episodes"] == 0
    assert report["audit_counts"]["order_jumps"] == 0
    assert report["audit_counts"]["incomplete_openings"] == 0
    if new_episode:
        issue = next(msg for msg in report["timestamp_issues"] if msg.startswith("#nuevo"))
        assert "first_move_sec=10s fuera del vídeo" in issue
        assert "analysis_start_sec=8s anterior a game_end_sec=10s" in issue
        assert "game_end_sec=10s fuera del vídeo" not in issue
    assert report["games_unique_matched_in_videos"] >= 200
    # Strict rule: nothing auto-promoted to verified / verified_exact without human review
    verified_count = report["appearances_by_match_status"].get("verified", 0)
    verified_exact_count = report["appearances_by_timestamp_status"].get("verified_exact", 0)

    conn = sqlite3.connect(db)
    try:
        db_verified_count = conn.execute(
            "SELECT COUNT(*) FROM video_appearances WHERE match_status = 'verified'"
        ).fetchone()[0]
        db_verified_exact_count = conn.execute(
            "SELECT COUNT(*) FROM video_appearances WHERE timestamp_status = 'verified_exact'"
        ).fetchone()[0]
        assert verified_count == db_verified_count
        assert verified_exact_count == db_verified_exact_count

        auto_promoted_match = conn.execute(
            """
            SELECT va.appearance_id
            FROM video_appearances va
            WHERE va.match_status = 'verified'
              AND NOT EXISTS (
                  SELECT 1 FROM verification_evidence ve
                  WHERE ve.appearance_id = va.appearance_id
                    AND ve.evidence_type = 'manual_human_check'
              )
            """
        ).fetchall()
        assert not auto_promoted_match, (
            f"Appearances auto-promoted to verified without manual_human_check: {auto_promoted_match}"
        )

        auto_promoted_ts = conn.execute(
            """
            SELECT va.appearance_id
            FROM video_appearances va
            WHERE va.timestamp_status = 'verified_exact'
              AND NOT EXISTS (
                  SELECT 1 FROM verification_evidence ve
                  WHERE ve.appearance_id = va.appearance_id
                    AND ve.evidence_type = 'manual_human_check'
              )
            """
        ).fetchall()
        assert not auto_promoted_ts, (
            f"Appearances auto-promoted to verified_exact without manual_human_check: {auto_promoted_ts}"
        )

        jobs_ok = conn.execute(
            "SELECT COUNT(*) FROM processing_jobs WHERE stage = 'match_video_games' AND status = 'ok'"
        ).fetchone()[0]
        assert jobs_ok >= 59, f"Expected >=59 logged match_video_games jobs, got {jobs_ok}"
    finally:
        conn.close()
