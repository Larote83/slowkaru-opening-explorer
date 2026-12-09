import csv
import hashlib
import io
import json
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

import chess
import chess.pgn
import requests

ACCOUNT = "ch355isgrt"
HEADERS = {"User-Agent": "SlowkaruOpeningExplorer/1.0 (personal educational project)"}
DB_PATH = Path("data/slowkaru.db")
RAW_CC_DIR = Path("data/raw/chesscom")
RAW_LI_DIR = Path("data/raw/lichess")
OPENINGS_DIR = Path("data/raw/openings")
for d in (RAW_CC_DIR, RAW_LI_DIR, OPENINGS_DIR):
    d.mkdir(parents=True, exist_ok=True)

FAMILY_ES = {
    "Caro-Kann Defense": "Defensa Caro-Kann",
    "Sicilian Defense": "Defensa Siciliana",
    "Scotch Game": "Apertura Escocesa",
    "Vienna Game": "Apertura Vienesa",
    "Ruy Lopez": "Apertura Española (Ruy López)",
    "French Defense": "Defensa Francesa",
    "Scandinavian Defense": "Defensa Escandinava",
    "London System": "Sistema Londres",
    "King's Indian Defense": "Defensa India de Rey",
    "Queen's Gambit Declined": "Gambito de Dama Declinado",
    "Queen's Gambit Accepted": "Gambito de Dama Aceptado",
    "Slav Defense": "Defensa Eslava",
    "Nimzo-Indian Defense": "Defensa Nimzoindia",
    "Italian Game": "Apertura Italiana",
    "Philidor Defense": "Defensa Filidor",
    "English Opening": "Apertura Inglesa",
}


def sync_lichess_openings(conn: sqlite3.Connection) -> dict[str, tuple[str, str]]:
    base = "https://raw.githubusercontent.com/lichess-org/chess-openings/master"
    epd_map: dict[str, tuple[str, str]] = {}

    for letter in "abcde":
        tsv_path = OPENINGS_DIR / f"{letter}.tsv"
        if not tsv_path.exists():
            r = requests.get(f"{base}/{letter}.tsv", headers=HEADERS, timeout=30)
            r.raise_for_status()
            tsv_path.write_text(r.text, encoding="utf-8")

        with tsv_path.open("r", encoding="utf-8") as f:
            reader = csv.DictReader(f, delimiter="\t")
            for row in reader:
                pgn_moves = row["pgn"]
                game = chess.pgn.read_game(io.StringIO(pgn_moves))
                if not game:
                    continue
                board = game.board()
                ply = 0
                for move in game.mainline_moves():
                    board.push(move)
                    ply += 1
                epd = board.epd()
                full_en = row["name"]
                parts = [p.strip() for p in full_en.split(":")]
                family_en = parts[0]
                rest = [p.strip() for p in parts[1].split(",")] if len(parts) > 1 else []
                variant_en = rest[0] if len(rest) > 0 else None
                subvariant_en = ", ".join(rest[1:]) if len(rest) > 1 else None

                conn.execute(
                    """
                    INSERT OR REPLACE INTO openings (
                        epd, eco, family_en, family_es, opening_en, opening_es,
                        variant_en, subvariant_en, full_name_en, defining_pgn, ply_depth
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        epd, row["eco"], family_en, FAMILY_ES.get(family_en),
                        family_en, FAMILY_ES.get(family_en),
                        variant_en, subvariant_en, full_en, pgn_moves, ply,
                    ),
                )
                epd_map[epd] = (row["eco"], full_en)
    conn.commit()
    return epd_map


def infer_opening_role(eco: str, hikaru_color: str) -> str:
    black_defenses = (
        eco.startswith("B") or ("C00" <= eco <= "C19") or ("E20" <= eco <= "E99")
    )
    if black_defenses:
        return "hikaru_plays" if hikaru_color == "black" else "hikaru_faces"
    return "hikaru_plays" if hikaru_color == "white" else "hikaru_faces"


def ingest_chesscom_archives(conn: sqlite3.Connection, epd_map: dict[str, tuple[str, str]]) -> None:
    archives_url = f"https://api.chess.com/pub/player/{ACCOUNT}/games/archives"
    r = requests.get(archives_url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    archives = r.json().get("archives", [])

    for idx, url in enumerate(archives):
        ym = "-".join(url.rstrip("/").split("/")[-2:])
        raw_path = RAW_CC_DIR / f"{ym}.json"
        is_latest = idx == len(archives) - 1
        if not raw_path.exists() or is_latest:
            resp = requests.get(url, headers=HEADERS, timeout=30)
            resp.raise_for_status()
            raw_path.write_text(resp.text, encoding="utf-8")
            time.sleep(0.5)

        data = json.loads(raw_path.read_text(encoding="utf-8"))
        for g in data.get("games", []):
            pgn_text = g.get("pgn")
            if not pgn_text:
                continue
            parsed = chess.pgn.read_game(io.StringIO(pgn_text))
            if not parsed:
                continue

            white = g.get("white", {})
            black = g.get("black", {})
            w_user = (white.get("username") or "").lower()
            b_user = (black.get("username") or "").lower()
            if w_user == ACCOUNT:
                h_color, h_elo = "white", white.get("rating")
                opp_user, opp_elo = black.get("username"), black.get("rating")
                h_res = white.get("result")
            elif b_user == ACCOUNT:
                h_color, h_elo = "black", black.get("rating")
                opp_user, opp_elo = white.get("username"), white.get("rating")
                h_res = black.get("result")
            else:
                continue

            draw_codes = {"agreed", "repetition", "stalemate", "insufficient", "50move", "timevsinsufficient"}
            outcome = "win" if h_res == "win" else ("draw" if h_res in draw_codes else "loss")

            board = parsed.board()
            san_list, uci_list, clocks, pos_rows = [], [], [], []
            deepest_epd, deepest_ply, deepest_eco = None, 0, parsed.headers.get("ECO", "")

            node = parsed
            ply = 0
            while node.variations:
                next_node = node.variation(0)
                move = next_node.move
                san = board.san(move)
                uci = move.uci()
                pos_rows.append((ply, board.epd(), board.turn, san, uci))
                board.push(move)
                ply += 1
                san_list.append(san)
                uci_list.append(uci)
                clocks.append(next_node.clock())
                cur_epd = board.epd()
                if cur_epd in epd_map:
                    deepest_epd = cur_epd
                    deepest_ply = ply
                    deepest_eco = epd_map[cur_epd][0]
                node = next_node
            pos_rows.append((ply, board.epd(), board.turn, None, None))

            moves_uci = " ".join(uci_list)
            moves_hash = hashlib.sha256(moves_uci.encode()).hexdigest()
            uid = f"chesscom:{g.get('uuid') or moves_hash[:16]}"
            end_ts = g.get("end_time")
            played_iso = datetime.fromtimestamp(end_ts, tz=timezone.utc).isoformat() if end_ts else None

            conn.execute(
                """
                INSERT OR IGNORE INTO games (
                    game_uid, source, source_account, source_url, played_at,
                    time_class, time_control, white_username, black_username,
                    white_elo, black_elo, hikaru_color, hikaru_elo,
                    opponent_username, opponent_elo, result, hikaru_outcome,
                    termination, eco_source, opening_epd, opening_depth_ply,
                    opening_role, moves_san, moves_uci, ply_count,
                    clocks_json, pgn_raw, raw_source_path, moves_hash
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    uid, "chesscom", ACCOUNT, g.get("url"), played_iso,
                    g.get("time_class"), str(g.get("time_control")),
                    white.get("username"), black.get("username"),
                    white.get("rating"), black.get("rating"),
                    h_color, h_elo, opp_user, opp_elo,
                    parsed.headers.get("Result", "*"), outcome,
                    parsed.headers.get("Termination"), parsed.headers.get("ECO"),
                    deepest_epd, deepest_ply,
                    infer_opening_role(deepest_eco, h_color) if deepest_eco else "neutral",
                    " ".join(san_list), moves_uci, ply,
                    json.dumps(clocks), pgn_text, str(raw_path), moves_hash,
                ),
            )

            for p_ply, p_epd, p_turn, n_san, n_uci in pos_rows:
                conn.execute(
                    "INSERT OR IGNORE INTO positions (epd, side_to_move) VALUES (?, ?)",
                    (p_epd, "w" if p_turn else "b"),
                )
                conn.execute(
                    """
                    INSERT OR IGNORE INTO game_positions (game_uid, ply, epd, next_move_san, next_move_uci)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (uid, p_ply, p_epd, n_san, n_uci),
                )
        conn.commit()


def download_lichess_validation_study() -> Path:
    out = RAW_LI_DIR / "ebNLDsrt.pgn"
    if not out.exists():
        r = requests.get("https://lichess.org/api/study/ebNLDsrt.pgn", headers=HEADERS, timeout=30)
        r.raise_for_status()
        out.write_text(r.text, encoding="utf-8")
    return out


if __name__ == "__main__":
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    epd_map = sync_lichess_openings(conn)
    ingest_chesscom_archives(conn, epd_map)
    download_lichess_validation_study()
    conn.close()
