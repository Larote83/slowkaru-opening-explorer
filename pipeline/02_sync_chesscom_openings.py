import argparse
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
    "Alekhine Defense": "Defensa Alekhine",
    "Benko Gambit": "Gambito Benko",
    "Benoni Defense": "Defensa Benoni",
    "Bird Opening": "Apertura Bird",
    "Bishop's Opening": "Apertura del Alfil",
    "Blackmar-Diemer Gambit": "Gambito Blackmar-Diemer",
    "Blackmar-Diemer Gambit Declined": "Gambito Blackmar-Diemer Declinado",
    "Bogo-Indian Defense": "Defensa Bogoindia",
    "Borg Defense": "Defensa Borg",
    "Budapest Defense": "Defensa Budapest",
    "Caro-Kann Defense": "Defensa Caro-Kann",
    "Catalan Opening": "Apertura Catalana",
    "Center Game": "Apertura del Centro",
    "Colle System": "Sistema Colle",
    "Czech Defense": "Defensa Checa",
    "Danish Gambit": "Gambito Danés",
    "Duras Gambit": "Gambito Duras",
    "Dutch Defense": "Defensa Holandesa",
    "Elephant Gambit": "Gambito Elefante",
    "English Opening": "Apertura Inglesa",
    "Englund Gambit": "Gambito Englund",
    "Four Knights Game": "Apertura de los Cuatro Caballos",
    "French Defense": "Defensa Francesa",
    "Giuoco Piano": "Giuoco Piano",
    "Goldsmith Defense": "Defensa Goldsmith",
    "Grünfeld Defense": "Defensa Grünfeld",
    "Grunfeld Defense": "Defensa Grünfeld",
    "Horwitz Defense": "Defensa Horwitz",
    "Hungarian Opening": "Apertura Húngara",
    "Indian Defense": "Defensa India",
    "Italian Game": "Apertura Italiana",
    "King's Gambit": "Gambito de Rey",
    "King's Gambit Accepted": "Gambito de Rey Aceptado",
    "King's Gambit Declined": "Gambito de Rey Declinado",
    "King's Indian Attack": "Ataque Indio de Rey",
    "King's Indian Defense": "Defensa India de Rey",
    "King's Knight Opening": "Apertura de Caballo de Rey",
    "King's Pawn Game": "Apertura de Peón de Rey",
    "Latvian Gambit": "Gambito Letón",
    "London System": "Sistema Londres",
    "Mieses Opening": "Apertura Mieses",
    "Modern Defense": "Defensa Moderna",
    "Neo-Grünfeld Defense": "Defensa Neo-Grünfeld",
    "Nimzo-Indian Defense": "Defensa Nimzoindia",
    "Nimzo-Larsen Attack": "Ataque Nimzo-Larsen",
    "Nimzowitsch Defense": "Defensa Nimzowitsch",
    "Old Indian Defense": "Defensa India Antigua",
    "Owen Defense": "Defensa Owen",
    "Paleface Attack": "Ataque Paleface (Paleface Attack)",
    "Petrov's Defense": "Defensa Petrov",
    "Philidor Defense": "Defensa Filidor",
    "Pirc Defense": "Defensa Pirc",
    "Polish Opening": "Apertura Polaca",
    "Ponziani Opening": "Apertura Ponziani",
    "Queen's Gambit": "Gambito de Dama",
    "Queen's Gambit Accepted": "Gambito de Dama Aceptado",
    "Queen's Gambit Declined": "Gambito de Dama Declinado",
    "Queen's Indian Defense": "Defensa India de Dama",
    "Queen's Pawn Game": "Apertura de Peón de Dama",
    "Rapport-Jobava System": "Sistema Jobava-Londres",
    "Rat Defense": "Defensa Rata",
    "Réti Opening": "Apertura Réti",
    "Reti Opening": "Apertura Réti",
    "Richter-Veresov Attack": "Ataque Richter-Veresov",
    "Robatsch Defense": "Defensa Robatsch",
    "Russian Game": "Defensa Petrov (Apertura Rusa)",
    "Ruy Lopez": "Apertura Española (Ruy López)",
    "Scandinavian Defense": "Defensa Escandinava",
    "Scotch Game": "Apertura Escocesa",
    "Semi-Slav Defense": "Defensa Semieslava",
    "Sicilian Defense": "Defensa Siciliana",
    "Slav Defense": "Defensa Eslava",
    "St. George Defense": "Defensa San Jorge",
    "Three Knights Opening": "Apertura de los Tres Caballos",
    "Torre Attack": "Ataque Torre",
    "Trompowsky Attack": "Ataque Trompowsky",
    "Two Knights Defense": "Defensa de los Dos Caballos",
    "Van Geet Opening": "Apertura Van Geet",
    "Van't Kruijs Opening": "Apertura Van't Kruijs",
    "Vienna Game": "Apertura Vienesa",
    "Vienna Gambit": "Gambito Vienés",
    "Ware Opening": "Apertura Ware",
    "Zukertort Opening": "Apertura Zukertort",
}

VARIANT_ES = {
    "Accelerated London System": "Sistema Londres acelerado",
    "Advance Variation": "Variante del avance",
    "Exchange Variation": "Variante del cambio",
    "Classical Variation": "Variante clásica",
    "Classical Defense": "Defensa clásica",
    "Colle System": "Sistema Colle",
    "Two Knights Attack": "Ataque de los dos caballos",
    "Two Knights Variation": "Variante de los dos caballos",
    "Two Pawns Attack": "Ataque de los dos peones",
    "Panov Attack": "Ataque Panov",
    "Dragon Variation": "Variante del Dragón",
    "Accelerated Dragon": "Dragón acelerado",
    "Hyperaccelerated Dragon": "Dragón hiperacelerado",
    "Najdorf Variation": "Variante Najdorf",
    "Alapin Variation": "Variante Alapin",
    "Closed": "Cerrada",
    "Closed Variation": "Variante cerrada",
    "Open": "Abierta",
    "Open Variation": "Variante abierta",
    "Main Line": "Línea principal",
    "Modern Variation": "Variante moderna",
    "Modern Variations": "Variantes modernas",
    "Normal Variation": "Variante normal",
    "Traditional": "Tradicional",
    "Fantasy Variation": "Variante de la fantasía",
    "Tartakower Variation": "Variante Tartakower",
    "Tarrasch Variation": "Variante Tarrasch",
    "Winawer Variation": "Variante Winawer",
    "Morphy Defense": "Defensa Morphy",
    "Berlin Defense": "Defensa Berlín",
    "Steinitz Defense": "Defensa Steinitz",
    "Marshall Attack": "Ataque Marshall",
    "Four Pawns Attack": "Ataque de los cuatro peones",
    "Sämisch Variation": "Variante Sämisch",
    "Fianchetto Variation": "Variante del fianchetto",
    "Orthodox Defense": "Defensa ortodoxa",
    "Accepted": "Aceptado",
    "Declined": "Declinado",
    "Symmetrical Variation": "Variante simétrica",
    "Reversed Sicilian": "Siciliana invertida",
    "King's English Variation": "Variante Inglesa de Rey",
    "King's Knight's Gambit": "Gambito de Caballo de Rey",
    "Dutch Variation": "Variante holandesa",
    "Anglo-Indian Defense": "Defensa Anglo-India",
    "Anglo-Slav Variation": "Variante Anglo-Eslava",
    "Sicilian Invitation": "Invitación Siciliana",
    "Wayward Queen Attack": "Ataque de la Dama Prematura (Wayward Queen)",
    "Scotch Gambit": "Gambito Escocés",
    "Evans Gambit": "Gambito Evans",
    "Fried Liver Attack": "Ataque Fegatello (Fried Liver)",
    "Vienna Gambit": "Gambito Vienés",
    "Falkbeer Variation": "Variante Falkbeer",
    "Max Lange Defense": "Defensa Max Lange",
    "Frankenstein-Dracula Variation": "Variante Frankenstein-Drácula",
    "Stafford Gambit": "Gambito Stafford",
    "Smith-Morra Gambit": "Gambito Smith-Morra",
    "Smith-Morra Gambit Accepted": "Gambito Smith-Morra Aceptado",
    "Smith-Morra Gambit Declined": "Gambito Smith-Morra Declinado",
    "Rossolimo Variation": "Variante Rossolimo",
    "Moscow Variation": "Variante Moscú",
    "Sveshnikov Variation": "Variante Sveshnikov",
    "Kan Variation": "Variante Kan",
    "Taimanov Variation": "Variante Taimanov",
    "Scheveningen Variation": "Variante Scheveningen",
    "Richter-Rauzer Variation": "Variante Richter-Rauzer",
    "Old Sicilian": "Siciliana antigua",
    "Bowdler Attack": "Ataque Bowdler",
    "Grand Prix Attack": "Ataque Grand Prix",
    "McDonnell Attack": "Ataque McDonnell",
    "Snyder Variation": "Variante Snyder",
}

WHITE_SYSTEM_VARIANTS = (
    "london system",
    "colle system",
    "wayward queen",
    "veresov",
    "jobava",
    "torre attack",
    "trompowsky",
    "blackmar",
    "smith-morra",
    "bowdler attack",
    "grand prix attack",
    "alapin",
    "closed",
    "rossolimo",
    "moscow variation",
)

BLACK_DEFENSE_FAMILIES = {
    "Russian Game",
    "Benko Gambit",
    "Englund Gambit",
    "Elephant Gambit",
    "Latvian Gambit",
    "Stafford Gambit",
}


def request_with_retry(url: str, max_retries: int = 4, timeout: int = 30) -> requests.Response:
    last_exc: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            r = requests.get(url, headers=HEADERS, timeout=timeout)
            if r.status_code in (429, 500, 502, 503, 504):
                retry_after = int(r.headers.get("Retry-After", 0) or 0)
                wait = max(retry_after, 3 * attempt)
                print(f"[HTTP {r.status_code}] {url} -> retry {attempt}/{max_retries} in {wait}s", flush=True)
                time.sleep(wait)
                continue
            r.raise_for_status()
            return r
        except requests.RequestException as exc:
            last_exc = exc
            if attempt < max_retries:
                wait = 3 * attempt
                print(f"[err] {url}: {exc} -> retry {attempt}/{max_retries} in {wait}s", flush=True)
                time.sleep(wait)
    if last_exc:
        raise last_exc
    raise RuntimeError(f"Failed to fetch {url} after {max_retries} retries")


def translate_opening_parts(
    family_en: str, variant_en: str | None, subvariant_en: str | None
) -> tuple[str | None, str | None, str | None, str]:
    family_es = FAMILY_ES.get(family_en)
    variant_es = VARIANT_ES.get(variant_en) if variant_en else None
    subvariant_es = VARIANT_ES.get(subvariant_en) if subvariant_en else None

    # Build Spanish display name, preserving English terms when no reliable translation exists
    fam_display = family_es or family_en
    tail_parts = []
    if variant_en:
        tail_parts.append(variant_es or variant_en)
    if subvariant_en:
        tail_parts.append(subvariant_es or subvariant_en)
    full_es = f"{fam_display}: {', '.join(tail_parts)}" if tail_parts else fam_display
    return family_es, variant_es, subvariant_es, full_es


def sync_lichess_openings(conn: sqlite3.Connection) -> dict[str, tuple[str, str, str]]:
    """Download lichess-org/chess-openings a-e.tsv and index by canonical EPD.

    Returns dict[epd] -> (eco, family_en, full_name_en).
    """
    base = "https://raw.githubusercontent.com/lichess-org/chess-openings/master"
    epd_map: dict[str, tuple[str, str, str]] = {}

    for letter in "abcde":
        tsv_path = OPENINGS_DIR / f"{letter}.tsv"
        if not tsv_path.exists():
            r = request_with_retry(f"{base}/{letter}.tsv")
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
                parts = [p.strip() for p in full_en.split(":", 1)]
                family_en = parts[0]
                rest = [p.strip() for p in parts[1].split(",")] if len(parts) > 1 else []
                variant_en = rest[0] if len(rest) > 0 else None
                subvariant_en = ", ".join(rest[1:]) if len(rest) > 1 else None
                family_es, variant_es, subvariant_es, full_es = translate_opening_parts(
                    family_en, variant_en, subvariant_en
                )

                conn.execute(
                    """
                    INSERT OR REPLACE INTO openings (
                        epd, eco, family_en, family_es, opening_en, opening_es,
                        variant_en, variant_es, subvariant_en, subvariant_es,
                        full_name_en, full_name_es, defining_pgn, ply_depth
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        epd, row["eco"], family_en, family_es,
                        family_en, family_es,
                        variant_en, variant_es, subvariant_en, subvariant_es,
                        full_en, full_es, pgn_moves, ply,
                    ),
                )
                epd_map[epd] = (row["eco"], family_en, full_en)
    conn.commit()
    print(f"Loaded {len(epd_map)} unique opening EPDs from lichess-org/chess-openings.", flush=True)
    return epd_map


def infer_opening_role(
    eco: str,
    family_en: str | None,
    hikaru_color: str,
    variant_en: str | None = None,
) -> str:
    if hikaru_color not in ("white", "black"):
        return "neutral"
    fam = (family_en or "").strip()
    var = (variant_en or "").strip().lower()

    # Specific White systems filed under generic Indian/Queen's Pawn/King's Pawn families
    if fam in ("Indian Defense", "Queen's Pawn Game", "King's Pawn Game") and any(
        k in var for k in ("london system", "colle system", "wayward queen", "veresov", "jobava", "torre", "trompowsky")
    ):
        return "hikaru_plays" if hikaru_color == "white" else "hikaru_faces"

    if fam in ("Queen's Gambit Declined", "Queen's Gambit Accepted", "Queen's Pawn Game", "King's Pawn Game"):
        return "mutual"
    is_black_defense = (
        fam.endswith("Defense")
        or fam.endswith("Countergambit")
        or fam in BLACK_DEFENSE_FAMILIES
    )
    if not fam and eco:
        is_black_defense = (
            eco.startswith("B")
            or ("C00" <= eco <= "C19")
            or ("C41" <= eco <= "C43")
            or ("D10" <= eco <= "D19")
            or ("D70" <= eco <= "D99")
            or ("E10" <= eco <= "E99")
        )
    if is_black_defense:
        return "hikaru_plays" if hikaru_color == "black" else "hikaru_faces"
    return "hikaru_plays" if hikaru_color == "white" else "hikaru_faces"


def refresh_game_opening_roles(conn: sqlite3.Connection) -> int:
    """Recompute opening_role for all games using refined opening taxonomy."""
    rows = conn.execute(
        """
        SELECT g.game_uid, g.hikaru_color, o.eco, o.family_en, o.variant_en
        FROM games g
        LEFT JOIN openings o ON o.epd = g.opening_epd
        """
    ).fetchall()
    updated = 0
    for uid, color, eco, fam, var in rows:
        role = infer_opening_role(eco or "", fam, color or "none", variant_en=var)
        conn.execute("UPDATE games SET opening_role = ? WHERE game_uid = ?", (role, uid))
        updated += 1
    conn.commit()
    return updated


def upsert_issue(
    conn: sqlite3.Connection,
    severity: str,
    category: str,
    description: str,
) -> None:
    row = conn.execute(
        """
        SELECT issue_id FROM issues
        WHERE video_id IS NULL AND category = ? AND description = ?
        """,
        (category, description),
    ).fetchone()
    if row is None:
        conn.execute(
            "INSERT INTO issues (severity, category, description) VALUES (?, ?, ?)",
            (severity, category, description),
        )


def ingest_chesscom_archives(
    conn: sqlite3.Connection, epd_map: dict[str, tuple[str, str, str]]
) -> dict[str, int]:
    # Save player profile and stats snapshots for account auditing
    for suffix, fname in (("", "_profile.json"), ("/stats", "_stats.json")):
        snap_url = f"https://api.chess.com/pub/player/{ACCOUNT}{suffix}"
        snap_resp = request_with_retry(snap_url)
        (RAW_CC_DIR / fname).write_text(snap_resp.text, encoding="utf-8")
        time.sleep(0.3)

    archives_url = f"https://api.chess.com/pub/player/{ACCOUNT}/games/archives"
    r = request_with_retry(archives_url)
    (RAW_CC_DIR / "_archives.json").write_text(r.text, encoding="utf-8")
    archives = r.json().get("archives", [])

    stats = {
        "archives_count": len(archives),
        "raw_games_seen": 0,
        "inserted_games": 0,
        "skipped_no_pgn": 0,
        "skipped_non_standard": 0,
        "skipped_other_account": 0,
        "moves_hash_collisions": 0,
    }

    for idx, url in enumerate(archives):
        ym = "-".join(url.rstrip("/").split("/")[-2:])
        raw_path = RAW_CC_DIR / f"{ym}.json"
        is_latest = idx == len(archives) - 1
        if not raw_path.exists() or is_latest:
            resp = request_with_retry(url)
            raw_path.write_text(resp.text, encoding="utf-8")
            time.sleep(0.5)

        data = json.loads(raw_path.read_text(encoding="utf-8"))
        games_in_month = data.get("games", [])
        print(f"Archive {ym}: {len(games_in_month)} raw games", flush=True)

        for g in games_in_month:
            stats["raw_games_seen"] += 1
            if g.get("rules") and g.get("rules") != "chess":
                stats["skipped_non_standard"] += 1
                upsert_issue(
                    conn,
                    "info",
                    "chesscom_non_standard",
                    f"Partida no estándar ({g.get('rules')}) omitida en {ym}: {g.get('url')}",
                )
                continue

            pgn_text = g.get("pgn")
            if not pgn_text:
                stats["skipped_no_pgn"] += 1
                upsert_issue(
                    conn,
                    "warning",
                    "chesscom_missing_pgn",
                    f"Partida sin PGN en {ym}: {g.get('url')}",
                )
                continue
            parsed = chess.pgn.read_game(io.StringIO(pgn_text))
            if not parsed:
                stats["skipped_no_pgn"] += 1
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
                stats["skipped_other_account"] += 1
                continue

            draw_codes = {"agreed", "repetition", "stalemate", "insufficient", "50move", "timevsinsufficient"}
            outcome = "win" if h_res == "win" else ("draw" if h_res in draw_codes else "loss")

            board = parsed.board()
            san_list, uci_list, clocks, pos_rows = [], [], [], []
            deepest_epd, deepest_ply = None, 0
            deepest_eco = parsed.headers.get("ECO", "")
            deepest_family: str | None = None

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
                    deepest_eco, deepest_family, _ = epd_map[cur_epd]
                node = next_node
            pos_rows.append((ply, board.epd(), board.turn, None, None))

            moves_uci = " ".join(uci_list)
            moves_hash = hashlib.sha256(moves_uci.encode()).hexdigest()
            uid = f"chesscom:{g.get('uuid') or moves_hash[:16]}"
            end_ts = g.get("end_time")
            played_iso = datetime.fromtimestamp(end_ts, tz=timezone.utc).isoformat() if end_ts else None

            # Check if a different game already has this exact moves_hash
            existing_hash = conn.execute(
                "SELECT game_uid, source_url FROM games WHERE moves_hash = ?", (moves_hash,)
            ).fetchone()
            if existing_hash and existing_hash[0] != uid:
                stats["moves_hash_collisions"] += 1
                upsert_issue(
                    conn,
                    "warning",
                    "moves_hash_collision",
                    f"Colisión exacta de moves_hash entre {uid} ({g.get('url')}) y {existing_hash[0]} ({existing_hash[1]}), ply={ply}.",
                )
                continue

            cur = conn.execute(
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
                    infer_opening_role(deepest_eco, deepest_family, h_color),
                    " ".join(san_list), moves_uci, ply,
                    json.dumps(clocks), pgn_text, str(raw_path), moves_hash,
                ),
            )
            if cur.rowcount > 0:
                stats["inserted_games"] += 1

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

    print("Chess.com ingest summary:", json.dumps(stats), flush=True)
    return stats


def download_lichess_validation_study() -> Path:
    # Prefer local attached files if already placed in data/raw/lichess/
    for candidate_name in ("ebNLDsrt.pgn", "Slowkaru_episodios_1-6.pgn"):
        candidate = RAW_LI_DIR / candidate_name
        if candidate.exists() and candidate.stat().st_size > 0:
            print(f"Using existing local Lichess study PGN: {candidate}", flush=True)
            return candidate

    out = RAW_LI_DIR / "ebNLDsrt.pgn"
    r = request_with_retry("https://lichess.org/api/study/ebNLDsrt.pgn")
    out.write_text(r.text, encoding="utf-8")
    print(f"Downloaded Lichess study to {out} ({len(r.text)} bytes)", flush=True)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync Chess.com archives, Lichess openings, and study PGN.")
    parser.add_argument(
        "--refresh-openings-only",
        action="store_true",
        help="Only refresh bilingual openings metadata and game opening_role locally without re-fetching Chess.com.",
    )
    args = parser.parse_args()

    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    cur = conn.execute(
        "INSERT INTO processing_jobs (stage, target, status) VALUES ('sync_chesscom_openings', ?, 'running')",
        ("openings_refresh" if args.refresh_openings_only else ACCOUNT,),
    )
    job_id = cur.lastrowid
    conn.commit()
    try:
        epd_map = sync_lichess_openings(conn)
        if args.refresh_openings_only:
            updated = refresh_game_opening_roles(conn)
            msg = f"openings={len(epd_map)}, refreshed_roles={updated}"
            print("DONE:", msg, flush=True)
        else:
            stats = ingest_chesscom_archives(conn, epd_map)
            refresh_game_opening_roles(conn)
            study_path = download_lichess_validation_study()
            msg = f"openings={len(epd_map)}, {json.dumps(stats)}, study={study_path}"
        conn.execute(
            "UPDATE processing_jobs SET status = 'ok', finished_at = datetime('now'), message = ? WHERE job_id = ?",
            (msg, job_id),
        )
        conn.commit()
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
    main()
