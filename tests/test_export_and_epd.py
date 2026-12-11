"""Automated tests for Phase 4 exporter, EPD transpositions, YouTube timestamp links, and exports."""

from __future__ import annotations

import csv
import io
import json
import re
import sqlite3
from pathlib import Path

import chess
import chess.pgn

DB_PATH = Path("data/slowkaru.db")
EXPORT_DIR = Path("web/public/data")


def test_all_static_export_files_exist_and_nonempty():
    expected = [
        "catalog.json",
        "epd_index.json",
        "slowkaru_all.csv",
        "slowkaru_all.json",
        "slowkaru_all.pgn",
        "slowkaru.db",
    ]
    for fname in expected:
        p = EXPORT_DIR / fname
        assert p.exists(), f"Missing exported file {p}"
        assert p.stat().st_size > 0, f"Empty exported file {p}"


def test_catalog_excludes_unused_chesscom_games_and_preserves_verification_truth():
    catalog = json.loads((EXPORT_DIR / "catalog.json").read_text(encoding="utf-8"))
    conn = sqlite3.connect(DB_PATH)
    try:
        unused_uids = {
            r[0]
            for r in conn.execute(
                """
                SELECT g.game_uid FROM games g
                LEFT JOIN video_appearances va ON va.game_uid = g.game_uid
                WHERE g.source = 'chesscom' AND va.appearance_id IS NULL
                """
            )
        }
        db_episode_ids = {row[0] for row in conn.execute("SELECT video_id FROM episodes")}
        db_app_count = conn.execute("SELECT COUNT(*) FROM video_appearances").fetchone()[0]
        db_verified_count = conn.execute(
            "SELECT COUNT(*) FROM video_appearances WHERE match_status = 'verified'"
        ).fetchone()[0]
    finally:
        conn.close()

    assert len(unused_uids) > 0
    exported_uids = {a["game_uid"] for a in catalog["appearances"] if a["game_uid"]}
    assert exported_uids.isdisjoint(unused_uids), "Unused ch355isgrt games leaked into catalog.json!"

    assert len(catalog["appearances"]) == db_app_count
    assert catalog["coverage"]["appearances_by_match_status"].get("verified", 0) == db_verified_count
    assert catalog["coverage"]["episodes_total"] == len(catalog["episodes"]) == len(db_episode_ids)
    assert {episode["video_id"] for episode in catalog["episodes"]} == db_episode_ids

    # Special appearance types remain clearly separated and labeled
    third_party = [a for a in catalog["appearances"] if a["appearance_type"] == "third_party_example"]
    assert len(third_party) >= 1
    assert any(a["video_id"] == "BrP9zrrBoog" for a in third_party)


def test_youtube_timestamp_links_are_well_formed():
    catalog = json.loads((EXPORT_DIR / "catalog.json").read_text(encoding="utf-8"))
    yt_re = re.compile(r"^https://www\.youtube\.com/watch\?v=[A-Za-z0-9_-]{11}&t=\d+s$")

    for a in catalog["appearances"]:
        if a["game_start_sec"] is not None:
            url = a["youtube_game_url"]
            assert url and yt_re.match(url), f"Invalid youtube_game_url: {url}"
            assert url.endswith(f"&t={a['game_start_sec']}s")
        if a["analysis_start_sec"] is not None:
            ana_url = a["youtube_analysis_url"]
            assert ana_url and yt_re.match(ana_url), f"Invalid youtube_analysis_url: {ana_url}"
            assert ana_url.endswith(f"&t={a['analysis_start_sec']}s")


def test_epd_index_supports_transpositions_and_continuations():
    catalog = json.loads((EXPORT_DIR / "catalog.json").read_text(encoding="utf-8"))
    epd_index = json.loads((EXPORT_DIR / "epd_index.json").read_text(encoding="utf-8"))

    # Starting position must contain all played matched appearances
    start_epd = chess.Board().epd()
    assert start_epd in epd_index
    start_entry = epd_index[start_epd]
    assert len(start_entry["a"]) == catalog["coverage"]["appearances_played_matched"]
    assert "e4" in start_entry["m"] and "d4" in start_entry["m"]
    assert start_entry["m"]["e4"]["n"] > 0

    # Transposition check: two different move orders reaching the same Caro-Kann EPD
    b1 = chess.Board()
    for mv in ("e4", "c6", "d4", "d5", "Nc3"):
        b1.push_san(mv)
    b2 = chess.Board()
    for mv in ("d4", "d5", "e4", "c6", "Nc3"):
        b2.push_san(mv)
    assert b1.epd() == b2.epd()
    # Canonical 4-field EPD after 1.e4 has '-' (no legal en passant), matching frontend canonicalEpd()
    b_e4 = chess.Board()
    b_e4.push_san("e4")
    assert b_e4.epd().endswith(" -")
    assert b_e4.epd() in epd_index

    # Verify Caro-Kann 1.e4 c6 has real Slowkaru appearances and continuations
    b_ck = chess.Board()
    b_ck.push_san("e4")
    b_ck.push_san("c6")
    ck_epd = b_ck.epd()
    assert ck_epd in epd_index
    assert len(epd_index[ck_epd]["a"]) >= 15
    assert "d4" in epd_index[ck_epd]["m"]

    # Ensure third_party_example and aborted appearances are NOT in epd_index
    non_played_ids = {
        a["appearance_id"]
        for a in catalog["appearances"]
        if a["appearance_type"] != "played"
    }
    assert set(start_entry["a"]).isdisjoint(non_played_ids)


def test_csv_and_pgn_exports_contain_slowkaru_headers_and_links():
    catalog = json.loads((EXPORT_DIR / "catalog.json").read_text(encoding="utf-8"))

    # CSV check
    with (EXPORT_DIR / "slowkaru_all.csv").open("r", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == len(catalog["appearances"])
    assert "youtube_game_url" in rows[0] and "full_name_es" in rows[0] and "match_status" in rows[0]

    # PGN check
    pgn_text = (EXPORT_DIR / "slowkaru_all.pgn").read_text(encoding="utf-8")
    buf = io.StringIO(pgn_text)
    parsed_count = 0
    while True:
        g = chess.pgn.read_game(buf)
        if g is None:
            break
        parsed_count += 1
        assert g.headers.get("SlowkaruEpisode"), "Missing SlowkaruEpisode PGN header"
        yt = g.headers.get("YouTubeVideo", "")
        assert "&t=" in yt and yt.endswith("s"), f"Invalid YouTubeVideo PGN header: {yt}"
        assert g.headers.get("VerificationStatus"), "Missing VerificationStatus PGN header"
    assert parsed_count == catalog["coverage"]["appearances_played_matched"]
