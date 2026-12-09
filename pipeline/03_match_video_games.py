import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

import chess

DB_PATH = Path("data/slowkaru.db")

NEW_GAME_CUES = [
    r"\bfirst game\b",
    r"\bnext game\b",
    r"\bsecond game\b",
    r"\bthird game\b",
    r"\bfourth game\b",
    r"\bnew 10[- ]minute\b",
    r"\bhit (?:the )?(?:play|start(?: game)?) button\b",
    r"\bone more game\b",
    r"\bfinal game\b",
]
ANALYSIS_CUES = [
    r"\bgame review\b",
    r"\bgo back to the (?:start|opening|beginning)\b",
    r"\btake a look at the analysis\b",
    r"\bpostgame\b",
]


@dataclass
class CueSegment:
    start_sec: int
    end_sec: int
    text: str
    color_hint: str | None
    spoken_moves: list[str]


def parse_vtt_timestamp(ts: str) -> int:
    parts = ts.replace(",", ".").split(":")
    if len(parts) == 3:
        h, m, s = int(parts[0]), int(parts[1]), float(parts[2])
    else:
        h, m, s = 0, int(parts[0]), float(parts[1])
    return int(h * 3600 + m * 60 + s)


def load_vtt_blocks(vtt_path: Path) -> list[tuple[int, str]]:
    blocks: list[tuple[int, str]] = []
    cur_sec: int | None = None
    cur_text: list[str] = []
    for raw in vtt_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if "-->" in line:
            if cur_sec is not None and cur_text:
                blocks.append((cur_sec, " ".join(cur_text)))
            cur_sec = parse_vtt_timestamp(line.split("-->")[0].strip())
            cur_text = []
        elif line and not line.startswith(("WEBVTT", "Kind:", "Language:")) and not line.isdigit():
            clean = re.sub(r"<[^>]+>", "", line)
            cur_text.append(clean)
    if cur_sec is not None and cur_text:
        blocks.append((cur_sec, " ".join(cur_text)))
    return blocks


def extract_spoken_squares_and_moves(text: str) -> list[str]:
    t = text.lower()
    replacements = {
        r"\bnight\b": "knight",
        r"\bbishop to\b": "bishop",
        r"\bknight to\b": "knight",
        r"\bqueen to\b": "queen",
        r"\brook to\b": "rook",
        r"\bpawn to\b": "",
    }
    for pat, rep in replacements.items():
        t = re.sub(pat, rep, t)

    piece_map = {"knight": "N", "bishop": "B", "rook": "R", "queen": "Q", "king": "K"}
    pattern = re.compile(r"\b(?:(knight|bishop|rook|queen|king)\s+)?([a-h][1-8])\b")
    out: list[str] = []
    for piece, sq in pattern.findall(t):
        tok = f"{piece_map[piece]}{sq}" if piece else sq
        if not out or out[-1] != tok:
            out.append(tok)
    return out[:18]


def segment_episode_from_vtt(vtt_path: Path) -> list[CueSegment]:
    blocks = load_vtt_blocks(vtt_path)
    cue_re = re.compile("|".join(NEW_GAME_CUES), re.IGNORECASE)
    starts: list[int] = []
    for sec, txt in blocks:
        if cue_re.search(txt):
            if not starts or (sec - starts[-1]) > 90:
                starts.append(sec)

    segments: list[CueSegment] = []
    for i, st in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else (blocks[-1][0] if blocks else st + 600)
        window_text = " ".join(txt for sec, txt in blocks if st <= sec <= min(end, st + 150))
        color = None
        if re.search(r"\b(white pieces?|have white|with white)\b", window_text, re.I):
            color = "white"
        elif re.search(r"\b(black pieces?|have black|with black)\b", window_text, re.I):
            color = "black"
        segments.append(
            CueSegment(
                start_sec=st,
                end_sec=end,
                text=window_text,
                color_hint=color,
                spoken_moves=extract_spoken_squares_and_moves(window_text),
            )
        )
    return segments


def score_candidate_games(
    conn: sqlite3.Connection,
    seg: CueSegment,
    published_at: str | None,
) -> list[tuple[int, str, str]]:
    q = "SELECT game_uid, hikaru_color, moves_san, played_at FROM games"
    params: list = []
    if seg.color_hint:
        q += " WHERE hikaru_color = ?"
        params.append(seg.color_hint)

    scored: list[tuple[int, str, str]] = []
    for uid, color, moves_san, played_at in conn.execute(q, params):
        if published_at and played_at and played_at[:10] > published_at[:10]:
            continue
        san_tokens = [m.replace("+", "").replace("#", "").replace("x", "") for m in moves_san.split()[:24]]
        idx = 0
        hits = 0
        for spoken in seg.spoken_moves:
            for j in range(idx, len(san_tokens)):
                if san_tokens[j].endswith(spoken) or san_tokens[j] == spoken:
                    hits += 1
                    idx = j + 1
                    break
        if hits >= 4:
            scored.append((hits, uid, f"Subsecuencia ASR: {hits} jugadas en orden ({color})"))

    scored.sort(reverse=True)
    return scored[:5]


def match_board_occupancy_masks(
    conn: sqlite3.Connection,
    observed_masks: list[tuple[int, int]],
) -> list[tuple[int, str]]:
    matches: list[tuple[int, str]] = []
    target_set = set(observed_masks)
    for uid, moves_uci in conn.execute("SELECT game_uid, moves_uci FROM games"):
        board = chess.Board()
        hits = 0
        for uci in moves_uci.split():
            board.push_uci(uci)
            pair = (int(board.occupied_co[chess.WHITE]), int(board.occupied_co[chess.BLACK]))
            if pair in target_set:
                hits += 1
        if hits >= 2:
            matches.append((hits, uid))
    matches.sort(reverse=True)
    return matches
