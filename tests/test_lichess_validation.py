"""Independent validation of the 14 Lichess study games (ebNLDsrt) against ch355isgrt games in SQLite."""

from __future__ import annotations

import hashlib
import io
import re
import sqlite3
from pathlib import Path

import chess
import chess.pgn
import pytest

DB_PATH = Path("data/slowkaru.db")
LICHESS_PGN_PATH = Path("data/raw/lichess/ebNLDsrt.pgn")


def load_lichess_study_games() -> list[dict]:
    assert LICHESS_PGN_PATH.exists(), f"Missing {LICHESS_PGN_PATH}"
    pgn_text = LICHESS_PGN_PATH.read_text(encoding="utf-8")
    buf = io.StringIO(pgn_text)
    games: list[dict] = []
    idx = 0
    while True:
        g = chess.pgn.read_game(buf)
        if g is None:
            break
        idx += 1
        board = g.board()
        uci_list: list[str] = []
        epds: list[str] = []
        for mv in g.mainline_moves():
            uci_list.append(mv.uci())
            board.push(mv)
            epds.append(board.epd())
        moves_uci = " ".join(uci_list)
        moves_hash = hashlib.sha256(moves_uci.encode()).hexdigest()
        event = g.headers.get("Event", "")
        # Extract episode number from chapter Event title (Episodes #1-#6)
        ep_m = re.search(r"(?:SPEEDRUN|EDUCATIONAL)\s+(\d+)(?:\b|_)", event, re.IGNORECASE)
        ep_num = int(ep_m.group(1)) if ep_m else None
        order_m = re.search(r"_G(\d+)\s*$", event)
        game_order = int(order_m.group(1)) if order_m else 1
        games.append(
            {
                "study_index": idx,
                "event": event,
                "episode_number": ep_num,
                "game_order": game_order,
                "study_eco": g.headers.get("ECO"),
                "uci_list": uci_list,
                "moves_uci": moves_uci,
                "moves_hash": moves_hash,
                "epds": epds,
            }
        )
    return games


def record_issue_if_new(conn: sqlite3.Connection, video_id: str | None, severity: str, category: str, desc: str) -> None:
    row = conn.execute(
        """
        SELECT issue_id FROM issues
        WHERE COALESCE(video_id, '') = COALESCE(?, '')
          AND category = ?
          AND description = ?
        """,
        (video_id, category, desc),
    ).fetchone()
    if row is None:
        conn.execute(
            "INSERT INTO issues (video_id, severity, category, description) VALUES (?, ?, ?, ?)",
            (video_id, severity, category, desc),
        )
        conn.commit()


def test_lichess_study_has_14_games_for_episodes_1_to_6():
    study_games = load_lichess_study_games()
    assert len(study_games) == 14, f"Expected 14 Lichess study games, found {len(study_games)}"
    ep_nums = sorted({g["episode_number"] for g in study_games})
    assert ep_nums == [1, 2, 3, 4, 5, 6], f"Unexpected episode numbers in Lichess study: {ep_nums}"


def test_lichess_14_games_match_chesscom_db_independently():
    assert DB_PATH.exists(), f"Missing database {DB_PATH}"
    study_games = load_lichess_study_games()

    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        # Verify episodes #1-#6 exist in episodes table
        ep_rows = {
            row[0]: (row[1], row[2])
            for row in conn.execute(
                "SELECT episode_number, video_id, published_at FROM episodes WHERE episode_number BETWEEN 1 AND 6"
            )
        }
        assert set(ep_rows.keys()) == {1, 2, 3, 4, 5, 6}, f"Missing episodes #1-#6 in SQLite: {ep_rows.keys()}"

        # Load openings EPD map for independent opening verification
        openings_epd = {
            row[0]: (row[1], row[2], row[3])
            for row in conn.execute("SELECT epd, eco, full_name_en, full_name_es FROM openings")
        }
        assert len(openings_epd) >= 3000, "Openings table appears empty or incomplete"

        all_db_games = conn.execute(
            """
            SELECT game_uid, moves_hash, moves_uci, hikaru_color, played_at,
                   opening_epd, hikaru_elo, opponent_username, opponent_elo, result
            FROM games
            WHERE source = 'chesscom'
            """
        ).fetchall()
        by_hash = {r[1]: r for r in all_db_games}

        exact_matches = 0
        prefix_matches = 0
        unmatched = []
        discrepancies = []

        for sg in study_games:
            ep_num = sg["episode_number"]
            vid, pub_at = ep_rows[ep_num]

            # 1) Exact moves_hash match
            db_row = by_hash.get(sg["moves_hash"])
            match_kind = "exact_hash"

            # 2) Fallback: exact move-sequence prefix match (>= 12 plies) in case Lichess study truncated/annotated tail
            if db_row is None:
                match_kind = "prefix_moves"
                for cand in all_db_games:
                    cand_uci = cand[2].split()
                    sg_uci = sg["uci_list"]
                    min_len = min(len(cand_uci), len(sg_uci))
                    if min_len >= 12 and cand_uci[:min_len] == sg_uci[:min_len]:
                        db_row = cand
                        break

            if db_row is None:
                unmatched.append(sg["event"])
                record_issue_if_new(
                    conn,
                    vid,
                    "warning",
                    "lichess_validation_mismatch",
                    f"Partida #{sg['study_index']} del estudio Lichess ({sg['event']}) no localizada en games (ch355isgrt).",
                )
                continue

            uid, _, db_uci_str, h_color, played_at, db_opening_epd, h_elo, opp, opp_elo, res = db_row

            if match_kind == "exact_hash":
                exact_matches += 1
            else:
                prefix_matches += 1
                msg = (
                    f"Partida #{sg['study_index']} ({sg['event']}) coincide por prefijo con {uid} "
                    f"pero difiere en longitud: estudio={len(sg['uci_list'])} plies vs Chess.com={len(db_uci_str.split())} plies."
                )
                discrepancies.append(msg)
                record_issue_if_new(conn, vid, "info", "lichess_validation_ply_diff", msg)

            # Check Hikaru color is valid
            assert h_color in ("white", "black"), f"Invalid hikaru_color {h_color} for {uid}"

            # Check physical causality: game played on/before episode publication date (+1 day TZ slack)
            if pub_at and played_at:
                assert played_at[:10] <= pub_at[:10], (
                    f"Causality error: {uid} played {played_at} AFTER Ep #{ep_num} published {pub_at}"
                )

            # Independent opening verification by EPD (handling transpositions!)
            study_deepest_epd = None
            for epd in sg["epds"]:
                if epd in openings_epd:
                    study_deepest_epd = epd
            assert study_deepest_epd is not None, f"No opening EPD matched for study game #{sg['study_index']}"
            assert db_opening_epd == study_deepest_epd, (
                f"Opening EPD mismatch on study #{sg['study_index']} ({uid}): "
                f"study={study_deepest_epd} ({openings_epd[study_deepest_epd]}) vs db={db_opening_epd}"
            )

        assert not unmatched, f"Unmatched Lichess study games: {unmatched}"
        assert exact_matches + prefix_matches == 14
    finally:
        conn.close()
