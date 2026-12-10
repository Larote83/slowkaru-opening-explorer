"""Hybrid video-to-Chess.com game matcher and timestamp locator (ASR + OpenCV + Bitboards).

Combines:
1. VTT transcript pre-segmentation (game cues, color hints, spoken moves, Game Review cues,
   and third-party example cues).
2. Adaptive OpenCV board detection & 1 fps boundary refinement (`cv_board_tracker.py`).
3. Bitboard occupancy matching against `games` (white/black piece masks across >= 3 distinct
   monotonic positions), corroborated with color, ASR moves, and physical causality
   (played_at <= published_at + 1 day; never publication date alone).
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import chess

from pipeline.cv_board_tracker import (
    DetectedGameSegment,
    VideoAccessError,
    download_video_lowres,
    mask_hamming,
    scan_video_for_games,
)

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
    r"\blet'?s (?:get|jump) (?:right )?into (?:a |the )?(?:first |next )?game\b",
]
ANALYSIS_CUES = [
    r"\bgame review\b",
    r"\bgo back to the (?:start|opening|beginning)\b",
    r"\btake a look at the analysis\b",
    r"\bpostgame\b",
    r"\blet'?s (?:review|check the review|look at the game)\b",
]
THIRD_PARTY_CUES = [
    r"\bphil gordon\b",
    r"\bphil ?no ?limits\b",
    r"\bgame (?:he|she|my friend|a viewer|a subscriber) played\b",
    r"\bsent me (?:a |this )?game\b",
    r"\bexample game\b",
    r"\bnot my game\b",
]


@dataclass
class CueSegment:
    start_sec: int
    end_sec: int
    text: str
    color_hint: str | None
    spoken_moves: list[str]
    analysis_sec: int | None = None


@dataclass
class GameBitboards:
    game_uid: str
    hikaru_color: str
    played_at: str | None
    hikaru_elo: int | None
    opponent_elo: int | None
    time_control: str | None
    moves_san: list[str]
    # List indexed by ply (0..ply_count): (white_mask, black_mask)
    masks: list[tuple[int, int]]


@dataclass
class BitboardMatchResult:
    game_uid: str
    exact_distinct_plies: int
    near_distinct_plies: int
    avg_hamming: float
    matched_plies: list[tuple[int, int, int]]  # (video_sec, game_ply, hamming)
    asr_hits: int
    score: float


def parse_vtt_timestamp(ts: str) -> int:
    parts = ts.replace(",", ".").split(":")
    if len(parts) == 3:
        h, m, s = int(parts[0]), int(parts[1]), float(parts[2])
    else:
        h, m, s = 0, int(parts[0]), float(parts[1])
    return int(h * 3600 + m * 60 + s)


def load_vtt_blocks(vtt_path: Path) -> list[tuple[int, str]]:
    if not vtt_path or not vtt_path.exists():
        return []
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
            if not cur_text or cur_text[-1] != clean:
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
    return out[:24]


def get_vtt_window_text(blocks: list[tuple[int, str]], start_sec: int, end_sec: int) -> str:
    return " ".join(txt for sec, txt in blocks if start_sec <= sec <= end_sec)


def find_intro_cue_before(blocks: list[tuple[int, str]], game_start_sec: int, lookback_sec: int = 45) -> int | None:
    cue_re = re.compile("|".join(NEW_GAME_CUES), re.IGNORECASE)
    lo = max(0, game_start_sec - lookback_sec)
    hits = [sec for sec, txt in blocks if lo <= sec <= game_start_sec and cue_re.search(txt)]
    return hits[0] if hits else None


def find_analysis_cue_in(blocks: list[tuple[int, str]], start_sec: int, end_sec: int) -> int | None:
    ana_re = re.compile("|".join(ANALYSIS_CUES), re.IGNORECASE)
    for sec, txt in blocks:
        if start_sec <= sec <= end_sec and ana_re.search(txt):
            return sec
    return None


def detect_third_party_cue(blocks: list[tuple[int, str]], start_sec: int, end_sec: int) -> str | None:
    txt = get_vtt_window_text(blocks, max(0, start_sec - 45), end_sec)
    for pat in THIRD_PARTY_CUES:
        m = re.search(pat, txt, re.IGNORECASE)
        if m:
            return m.group(0)
    return None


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
        window_text = get_vtt_window_text(blocks, st, min(end, st + 150))
        color = None
        if re.search(r"\b(white pieces?|have white|with white)\b", window_text, re.I):
            color = "white"
        elif re.search(r"\b(black pieces?|have black|with black)\b", window_text, re.I):
            color = "black"
        ana_sec = find_analysis_cue_in(blocks, st + 60, end)
        segments.append(
            CueSegment(
                start_sec=st,
                end_sec=end,
                text=window_text,
                color_hint=color,
                spoken_moves=extract_spoken_squares_and_moves(window_text),
                analysis_sec=ana_sec,
            )
        )
    return segments


def count_asr_subsequence_hits(spoken_moves: list[str], moves_san: list[str]) -> int:
    if not spoken_moves or not moves_san:
        return 0
    san_tokens = [m.replace("+", "").replace("#", "").replace("x", "") for m in moves_san[:28]]
    idx = 0
    hits = 0
    for spoken in spoken_moves:
        for j in range(idx, len(san_tokens)):
            if san_tokens[j].endswith(spoken) or san_tokens[j] == spoken:
                hits += 1
                idx = j + 1
                break
    return hits


def score_candidate_games(
    conn: sqlite3.Connection,
    seg: CueSegment,
    published_at: str | None,
) -> list[tuple[int, str, str]]:
    """ASR-only fallback candidate scorer (NEVER promotes to verified)."""
    q = "SELECT game_uid, hikaru_color, moves_san, played_at FROM games"
    params: list = []
    if seg.color_hint:
        q += " WHERE hikaru_color = ?"
        params.append(seg.color_hint)

    max_date = None
    if published_at:
        try:
            max_date = (datetime.fromisoformat(published_at[:10]) + timedelta(days=1)).strftime("%Y-%m-%d")
        except ValueError:
            max_date = published_at[:10]

    scored: list[tuple[int, str, str]] = []
    for uid, color, moves_san, played_at in conn.execute(q, params):
        if max_date and played_at and played_at[:10] > max_date:
            continue
        hits = count_asr_subsequence_hits(seg.spoken_moves, moves_san.split())
        if hits >= 4:
            scored.append((hits, uid, f"Subsecuencia ASR: {hits} jugadas en orden ({color})"))

    scored.sort(reverse=True)
    return scored[:5]


def load_game_bitboard_index(conn: sqlite3.Connection) -> list[GameBitboards]:
    """Build in-memory (white_mask, black_mask) trajectory index for all games in SQLite."""
    index: list[GameBitboards] = []
    rows = conn.execute(
        """
        SELECT game_uid, hikaru_color, played_at, hikaru_elo, opponent_elo,
               time_control, moves_san, moves_uci
        FROM games
        WHERE source = 'chesscom'
        ORDER BY played_at ASC
        """
    ).fetchall()

    for uid, color, played_at, h_elo, o_elo, tc, san_str, uci_str in rows:
        board = chess.Board()
        masks: list[tuple[int, int]] = [
            (int(board.occupied_co[chess.WHITE]), int(board.occupied_co[chess.BLACK]))
        ]
        for uci in (uci_str or "").split():
            try:
                board.push_uci(uci)
            except ValueError:
                break
            masks.append((int(board.occupied_co[chess.WHITE]), int(board.occupied_co[chess.BLACK])))
        index.append(
            GameBitboards(
                game_uid=uid,
                hikaru_color=color or "unknown",
                played_at=played_at,
                hikaru_elo=h_elo,
                opponent_elo=o_elo,
                time_control=tc,
                moves_san=(san_str or "").split(),
                masks=masks,
            )
        )
    return index


def match_segment_against_bitboards(
    seg: DetectedGameSegment,
    game_index: list[GameBitboards],
    published_at: str | None = None,
    spoken_moves: list[str] | None = None,
    used_game_uids: set[str] | None = None,
) -> list[BitboardMatchResult]:
    """Match a CV segment's sampled (white_mask, black_mask) frames against Chess.com games.

    Uses monotonic ply matching across >= 3 distinctive positions (ply >= 4), requiring
    color consistency and physical causality (played_at <= published_at + 1 day).
    """
    if not seg.observations:
        return []

    max_date = None
    if published_at:
        try:
            max_date = (datetime.fromisoformat(published_at[:10]) + timedelta(days=1)).strftime("%Y-%m-%d")
        except ValueError:
            max_date = published_at[:10]

    # Sample up to 35 evenly spaced observations for speed
    obs = seg.observations
    if len(obs) > 35:
        step = max(1, len(obs) // 35)
        obs = obs[::step]

    candidates: list[BitboardMatchResult] = []
    for g in game_index:
        if g.hikaru_color != seg.orientation:
            continue
        if max_date and g.played_at and g.played_at[:10] > max_date:
            continue
        if len(g.masks) < 6:
            continue

        # Greedy monotonic matching of observations to distinctive plies (>= 4)
        min_ply = 4
        matched: list[tuple[int, int, int]] = []  # (sec, ply, hamming)
        seen_plies: set[int] = set()
        exact_plies: set[int] = set()

        for sec, ow, ob in obs:
            best_d = 99
            best_p = -1
            for p in range(min_ply, len(g.masks)):
                gw, gb = g.masks[p]
                d = mask_hamming(ow, ob, gw, gb)
                if d < best_d:
                    best_d = d
                    best_p = p
                    if d == 0:
                        break
            if best_d <= 3 and best_p >= 4:
                matched.append((sec, best_p, best_d))
                seen_plies.add(best_p)
                if best_d == 0:
                    exact_plies.add(best_p)
                # Advance monotonic lower bound slightly (allow small slack in case of noise)
                min_ply = max(4, best_p - 1)

        near_cnt = len(seen_plies)
        exact_cnt = len(exact_plies)
        if near_cnt < 2:
            continue

        avg_h = sum(d for _, _, d in matched) / len(matched)
        asr_hits = count_asr_subsequence_hits(spoken_moves or [], g.moves_san)

        # Penalize games already assigned to an earlier segment in the same episode
        reuse_penalty = -3.0 if (used_game_uids and g.game_uid in used_game_uids) else 0.0
        score = exact_cnt * 3.0 + near_cnt * 1.5 - avg_h * 1.2 + min(asr_hits, 8) * 0.2 + reuse_penalty
        candidates.append(
            BitboardMatchResult(
                game_uid=g.game_uid,
                exact_distinct_plies=exact_cnt,
                near_distinct_plies=near_cnt,
                avg_hamming=round(avg_h, 3),
                matched_plies=matched,
                asr_hits=asr_hits,
                score=round(score, 3),
            )
        )

    candidates.sort(key=lambda c: (c.score, c.exact_distinct_plies, c.near_distinct_plies, -c.avg_hamming), reverse=True)
    return candidates[:5]


def match_board_occupancy_masks(
    conn: sqlite3.Connection,
    observed_masks: list[tuple[int, int]],
) -> list[tuple[int, str]]:
    """Simple helper kept for backwards compatibility with unit tests."""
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


def _scan_worker(args_tuple: tuple[str, list[int], int]) -> tuple[str, list[DetectedGameSegment], str | None]:
    """Top-level worker function for parallel download + OpenCV scanning (no SQLite access)."""
    video_id, chapter_starts, coarse_step_sec = args_tuple
    try:
        video_path = download_video_lowres(video_id)
        segs, _ = scan_video_for_games(
            video_path,
            coarse_step_sec=coarse_step_sec,
            extra_probe_secs=chapter_starts,
        )
        return video_id, segs, None
    except Exception as exc:
        return video_id, [], str(exc)


def process_episode(
    conn: sqlite3.Connection,
    video_id: str,
    game_index: list[GameBitboards],
    use_cv: bool = True,
    coarse_step_sec: int = 5,
    replace_existing: bool = True,
    precomputed_cv: tuple[list[DetectedGameSegment], str | None] | None = None,
) -> dict:
    """Run hybrid ASR + CV matching for a single episode and persist appearances + evidences."""
    ep = conn.execute(
        """
        SELECT video_id, episode_number, episode_label, title, published_at,
               duration_sec, subtitle_path, chapters_json
        FROM episodes WHERE video_id = ?
        """,
        (video_id,),
    ).fetchone()
    if not ep:
        raise ValueError(f"Episode {video_id} not found in SQLite")

    _, ep_num, ep_label, title, published_at, duration_sec, sub_path_str, chapters_json = ep
    vtt_path = Path(sub_path_str) if sub_path_str else None
    vtt_blocks = load_vtt_blocks(vtt_path) if vtt_path and vtt_path.exists() else []
    chapters = json.loads(chapters_json) if chapters_json else []
    chapter_starts = [int(c["start_time"]) for c in chapters if "start_time" in c]

    job_cur = conn.execute(
        "INSERT INTO processing_jobs (stage, target, status) VALUES ('match_video_games', ?, 'running')",
        (video_id,),
    )
    job_id = job_cur.lastrowid
    conn.commit()

    try:
        return _process_episode_body(
            conn=conn,
            job_id=job_id,
            video_id=video_id,
            ep_num=ep_num,
            ep_label=ep_label,
            published_at=published_at,
            vtt_path=vtt_path,
            vtt_blocks=vtt_blocks,
            chapter_starts=chapter_starts,
            game_index=game_index,
            use_cv=use_cv,
            coarse_step_sec=coarse_step_sec,
            replace_existing=replace_existing,
            precomputed_cv=precomputed_cv,
        )
    except Exception as exc:
        conn.execute(
            "UPDATE processing_jobs SET status = 'failed', finished_at = datetime('now'), message = ? WHERE job_id = ?",
            (str(exc), job_id),
        )
        conn.execute(
            "UPDATE episodes SET processing_status = 'error', updated_at = datetime('now') WHERE video_id = ?",
            (video_id,),
        )
        conn.commit()
        raise


def _process_episode_body(
    conn: sqlite3.Connection,
    job_id: int,
    video_id: str,
    ep_num: int | None,
    ep_label: str | None,
    published_at: str | None,
    vtt_path: Path | None,
    vtt_blocks: list[tuple[int, str]],
    chapter_starts: list[int],
    game_index: list[GameBitboards],
    use_cv: bool,
    coarse_step_sec: int,
    replace_existing: bool,
    precomputed_cv: tuple[list[DetectedGameSegment], str | None] | None,
) -> dict:
    if replace_existing:
        conn.execute(
            """
            UPDATE issues SET appearance_id = NULL
            WHERE appearance_id IN (SELECT appearance_id FROM video_appearances WHERE video_id = ?)
            """,
            (video_id,),
        )
        conn.execute("DELETE FROM video_appearances WHERE video_id = ?", (video_id,))
        conn.commit()

    cv_segments: list[DetectedGameSegment] = []
    cv_error: str | None = None

    if use_cv:
        if precomputed_cv is not None:
            cv_segments, cv_error = precomputed_cv
            if cv_error:
                conn.execute(
                    """
                    INSERT INTO issues (video_id, severity, category, description)
                    VALUES (?, 'warning', 'cv_video_access', ?)
                    """,
                    (video_id, f"Análisis visual no disponible; usando fallback ASR: {cv_error}"),
                )
                conn.commit()
        else:
            try:
                video_path = download_video_lowres(video_id)
                cv_segments, _ = scan_video_for_games(
                    video_path,
                    coarse_step_sec=coarse_step_sec,
                    extra_probe_secs=chapter_starts,
                )
            except VideoAccessError as exc:
                cv_error = str(exc)
                conn.execute(
                    """
                    INSERT INTO issues (video_id, severity, category, description)
                    VALUES (?, 'warning', 'cv_video_access', ?)
                    """,
                    (video_id, f"Análisis visual no disponible; usando fallback ASR: {cv_error}"),
                )
                conn.commit()

    summary = {
        "video_id": video_id,
        "episode_number": ep_num,
        "episode_label": ep_label,
        "mode": "hybrid_cv_asr" if (use_cv and not cv_error) else "asr_only_fallback",
        "cv_error": cv_error,
        "appearances": [],
    }

    if use_cv and not cv_error:
        used_uids: set[str] = set()
        app_id_by_game_uid: dict[str, int] = {}
        order = 0
        prev_app_id: int | None = None
        prev_app_type: str | None = None
        prev_orient: str | None = None
        prev_end_sec: int | None = None
        prev_game_uid: str | None = None
        prev_in_analysis: bool = False

        for seg in cv_segments:
            # Skip idle pre-game Chess.com lobby / brief UI transitions with zero moves played
            if seg.first_move_sec is None and seg.max_departures_from_init == 0:
                continue
            if seg.segment_index == 1 and seg.game_start_sec <= 5 and seg.first_move_sec is None:
                continue

            win_end = seg.game_end_sec or (seg.game_start_sec + 300)
            win_text = get_vtt_window_text(vtt_blocks, seg.game_start_sec, min(win_end, seg.game_start_sec + 180))
            spoken = extract_spoken_squares_and_moves(win_text)
            intro_sec = find_intro_cue_before(vtt_blocks, seg.game_start_sec)
            ana_sec = seg.analysis_start_sec
            if ana_sec is None and seg.game_end_sec:
                ana_sec = find_analysis_cue_in(vtt_blocks, seg.game_end_sec - 15, seg.game_end_sec + 90)
            third_party_hit = detect_third_party_cue(vtt_blocks, seg.game_start_sec, win_end)

            # Check if this segment is actually Game Review / post-game analysis / hypothetical rewind
            # of ANY game already played in this episode, or of the previous played/third-party appearance
            if not seg.is_aborted and (prev_app_id is not None or app_id_by_game_uid):
                cand_check = match_segment_against_bitboards(
                    seg,
                    game_index,
                    published_at=published_at,
                    spoken_moves=spoken,
                    used_game_uids=set(),  # do not penalize earlier episode games when checking replay!
                )
                top_c = cand_check[0] if cand_check else None
                matches_earlier_in_ep = (
                    top_c is not None
                    and top_c.game_uid in app_id_by_game_uid
                    and top_c.near_distinct_plies >= 2
                )
                matches_other_strongly = (
                    top_c is not None
                    and top_c.game_uid not in app_id_by_game_uid
                    and (
                        (top_c.exact_distinct_plies >= 3 and top_c.avg_hamming <= 1.2)
                        or (top_c.near_distinct_plies >= 5 and top_c.avg_hamming <= 1.0)
                    )
                )
                near_prev_end = (
                    prev_end_sec is not None
                    and abs(seg.game_start_sec - prev_end_sec) <= 45
                )
                has_ana_cue = (
                    find_analysis_cue_in(
                        vtt_blocks,
                        max(0, seg.game_start_sec - 25),
                        seg.game_start_sec + 45,
                    )
                    is not None
                )
                same_orient = prev_app_id is not None and prev_orient == seg.orientation
                is_third_party_cont = (
                    same_orient
                    and prev_app_type == "third_party_example"
                    and not matches_other_strongly
                    and near_prev_end
                )
                is_game_review_cont = (
                    not matches_other_strongly
                    and (
                        matches_earlier_in_ep
                        or (
                            same_orient
                            and prev_app_type == "played"
                            and (prev_in_analysis or (near_prev_end and (has_ana_cue or top_c is None or top_c.exact_distinct_plies < 3)))
                        )
                    )
                )
                if is_game_review_cont or is_third_party_cont:
                    target_app_id = (
                        app_id_by_game_uid[top_c.game_uid]
                        if (matches_earlier_in_ep and top_c is not None)
                        else prev_app_id
                    )
                    new_ana_end = seg.game_end_sec or win_end
                    conn.execute(
                        """
                        UPDATE video_appearances
                        SET analysis_start_sec = COALESCE(analysis_start_sec, ?),
                            analysis_end_sec = MAX(COALESCE(analysis_end_sec, 0), ?),
                            updated_at = datetime('now')
                        WHERE appearance_id = ?
                        """,
                        (seg.game_start_sec, new_ana_end, target_app_id),
                    )
                    conn.execute(
                        """
                        INSERT INTO verification_evidence (appearance_id, evidence_type, detail)
                        VALUES (?, 'cv_fen_match', ?)
                        """,
                        (
                            target_app_id,
                            f"Análisis/Game Review o rebobinado detectado en {seg.game_start_sec}s–{new_ana_end}s "
                            f"(orientación={seg.orientation}, replay_same_ep={matches_earlier_in_ep}, ana_cue={has_ana_cue}).",
                        ),
                    )
                    for item in summary["appearances"]:
                        if item["appearance_id"] == target_app_id:
                            item["analysis_start_sec"] = item["analysis_start_sec"] or seg.game_start_sec
                            break
                    prev_end_sec = new_ana_end
                    prev_in_analysis = True
                    continue

            order += 1

            if seg.is_aborted:
                app_type = "aborted"
                game_uid = None
                match_status = "not_found"
                ts_status = "estimated_cv"
                notes = (
                    f"Partida abortada/sin avance real detectada por CV (max_dep={seg.max_departures_from_init}, "
                    f"first_move_sec={seg.first_move_sec})."
                )
                evidences = [
                    (
                        "cv_fen_match",
                        f"Inicio tablero en {seg.game_start_sec}s ({seg.orientation}) sin avance real (max_dep={seg.max_departures_from_init}); clasificada como aborted.",
                    )
                ]
            else:
                matches = match_segment_against_bitboards(
                    seg,
                    game_index,
                    published_at=published_at,
                    spoken_moves=spoken,
                    used_game_uids=used_uids,
                )
                top = matches[0] if matches else None
                runner = matches[1] if len(matches) > 1 else None
                margin = (top.score - runner.score) if (top and runner) else (top.score if top else 0.0)

                strong_cv = (
                    top is not None
                    and (
                        (top.exact_distinct_plies >= 3 and top.avg_hamming <= 1.2)
                        or (top.near_distinct_plies >= 5 and top.avg_hamming <= 1.0)
                    )
                    and margin >= 2.0
                )
                moderate_cv = top is not None and top.near_distinct_plies >= 3 and top.avg_hamming <= 1.8

                if strong_cv and top is not None:
                    app_type = "played"
                    game_uid = top.game_uid
                    used_uids.add(game_uid)
                    # Strong CV occupancy match -> high_confidence_unverified_ts until human/visual TS check
                    match_status = "high_confidence_unverified_ts"
                    ts_status = "estimated_cv"
                    notes = (
                        f"CV bitboard match: {top.exact_distinct_plies} exact / {top.near_distinct_plies} near plies "
                        f"(avg_hamming={top.avg_hamming}, margin={margin:.1f}, asr_hits={top.asr_hits})."
                    )
                    if seg.grid_clipped_edges:
                        notes += f" Tablero recortado en: {','.join(seg.grid_clipped_edges)}."
                    sample_desc = ", ".join(
                        f"{s}s->ply{p}(d={d})" for s, p, d in top.matched_plies[:6]
                    )
                    evidences = [
                        (
                            "cv_fen_match",
                            f"Coincidencia de máscaras de ocupación W/B en {top.near_distinct_plies} plies distintos "
                            f"({top.exact_distinct_plies} exactos, d_med={top.avg_hamming}): {sample_desc}",
                        ),
                        (
                            "elo_and_color_match",
                            f"Orientación visual del tablero={seg.orientation} coherente con {top.game_uid}",
                        ),
                    ]
                    if top.asr_hits >= 2:
                        evidences.append(
                            ("asr_moves_match", f"ASR corrobora {top.asr_hits} jugadas en orden: {' '.join(spoken[:10])}")
                        )
                elif moderate_cv and top is not None:
                    app_type = "played"
                    game_uid = top.game_uid
                    match_status = "probable" if margin >= 1.0 else "conflict"
                    ts_status = "estimated_cv"
                    notes = (
                        f"Match CV moderado/ambiguo: {top.exact_distinct_plies} exact / {top.near_distinct_plies} near "
                        f"(avg_hamming={top.avg_hamming}, margin={margin:.1f}). Requiere revisión en review_server.py."
                    )
                    evidences = [
                        (
                            "cv_fen_match",
                            f"Candidata {top.game_uid}: {top.near_distinct_plies} plies (d_med={top.avg_hamming}, margin={margin:.1f})",
                        )
                    ]
                else:
                    # Real chess board with moves advancing, but ZERO matches in ch355isgrt
                    game_uid = None
                    ts_status = "estimated_cv"
                    if third_party_hit:
                        app_type = "third_party_example"
                        match_status = "not_found"
                        notes = (
                            f"Partida de tercero detectada (indicio ASR='{third_party_hit}') sin coincidencia en ch355isgrt "
                            f"(obs={len(seg.observations)}, max_dep={seg.max_departures_from_init})."
                        )
                    else:
                        app_type = "played"
                        match_status = "not_found"
                        notes = (
                            f"Partida detectada en vídeo sin coincidencia en ch355isgrt "
                            f"(obs={len(seg.observations)}, max_dep={seg.max_departures_from_init})."
                        )
                    evidences = [
                        (
                            "cv_fen_match",
                            f"Tablero activo ({seg.orientation}, {len(seg.observations)} muestras, max_dep={seg.max_departures_from_init}) sin match en ch355isgrt.",
                        )
                    ]

            cur = conn.execute(
                """
                INSERT INTO video_appearances (
                    video_id, game_uid, appearance_order, appearance_type,
                    introduction_start_sec, game_start_sec, first_move_sec,
                    game_end_sec, analysis_start_sec, analysis_end_sec,
                    match_status, timestamp_status, observed_color,
                    observed_moves_prefix, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    video_id,
                    game_uid,
                    order,
                    app_type,
                    intro_sec,
                    seg.game_start_sec,
                    seg.first_move_sec,
                    seg.game_end_sec,
                    ana_sec,
                    seg.analysis_end_sec,
                    match_status,
                    ts_status,
                    seg.orientation,
                    " ".join(spoken[:12]) if spoken else None,
                    notes,
                ),
            )
            app_id = cur.lastrowid
            for ev_type, ev_detail in evidences:
                conn.execute(
                    """
                    INSERT INTO verification_evidence (appearance_id, evidence_type, detail)
                    VALUES (?, ?, ?)
                    """,
                    (app_id, ev_type, ev_detail),
                )
            summary["appearances"].append(
                {
                    "appearance_id": app_id,
                    "order": order,
                    "appearance_type": app_type,
                    "game_uid": game_uid,
                    "orientation": seg.orientation,
                    "game_start_sec": seg.game_start_sec,
                    "first_move_sec": seg.first_move_sec,
                    "game_end_sec": seg.game_end_sec,
                    "analysis_start_sec": ana_sec,
                    "match_status": match_status,
                    "timestamp_status": ts_status,
                    "notes": notes,
                }
            )
            if app_type in ("played", "third_party_example"):
                prev_app_id = app_id
                prev_app_type = app_type
                prev_orient = seg.orientation
                prev_end_sec = seg.analysis_end_sec or seg.game_end_sec
                prev_game_uid = game_uid
                if game_uid:
                    app_id_by_game_uid[game_uid] = app_id
                prev_in_analysis = ana_sec is not None
    else:
        # Strict ASR-only fallback: NEVER assign verified or verified_exact
        asr_segs = segment_episode_from_vtt(vtt_path) if vtt_path and vtt_path.exists() else []
        for idx, aseg in enumerate(asr_segs, start=1):
            cands = score_candidate_games(conn, aseg, published_at)
            best_uid = cands[0][1] if cands else None
            match_status = "probable" if best_uid else "pending_review"
            cur = conn.execute(
                """
                INSERT INTO video_appearances (
                    video_id, game_uid, appearance_order, appearance_type,
                    game_start_sec, analysis_start_sec,
                    match_status, timestamp_status, observed_color,
                    observed_moves_prefix, notes
                ) VALUES (?, ?, ?, 'played', ?, ?, ?, 'estimated_asr', ?, ?, ?)
                """,
                (
                    video_id,
                    best_uid,
                    idx,
                    aseg.start_sec,
                    aseg.analysis_sec,
                    match_status,
                    aseg.color_hint or "unknown",
                    " ".join(aseg.spoken_moves[:12]) if aseg.spoken_moves else None,
                    "Fallback ASR únicamente; requiere verificación visual o manual.",
                ),
            )
            app_id = cur.lastrowid
            if cands:
                conn.execute(
                    "INSERT INTO verification_evidence (appearance_id, evidence_type, detail) VALUES (?, 'asr_moves_match', ?)",
                    (app_id, cands[0][2]),
                )
            summary["appearances"].append(
                {
                    "appearance_id": app_id,
                    "order": idx,
                    "appearance_type": "played",
                    "game_uid": best_uid,
                    "orientation": aseg.color_hint or "unknown",
                    "game_start_sec": aseg.start_sec,
                    "first_move_sec": None,
                    "game_end_sec": None,
                    "analysis_start_sec": aseg.analysis_sec,
                    "match_status": match_status,
                    "timestamp_status": "estimated_asr",
                }
            )

    played_count = sum(1 for a in summary["appearances"] if a["appearance_type"] == "played")
    matched_count = sum(1 for a in summary["appearances"] if a.get("game_uid") is not None)
    conn.execute(
        """
        UPDATE episodes
        SET processing_status = 'matched',
            detected_games_count = ?,
            updated_at = datetime('now')
        WHERE video_id = ?
        """,
        (played_count, video_id),
    )
    job_msg = (
        f"mode={summary['mode']}, appearances={len(summary['appearances'])}, "
        f"played={played_count}, matched={matched_count}"
    )
    conn.execute(
        "UPDATE processing_jobs SET status = 'ok', finished_at = datetime('now'), message = ? WHERE job_id = ?",
        (job_msg, job_id),
    )
    conn.commit()
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Match Slowkaru video segments to Chess.com games.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--videos", nargs="+", help="List of YouTube video IDs to process.")
    group.add_argument(
        "--all-pending",
        action="store_true",
        help="Incrementally process all episodes not yet in 'matched' or 'audited' status.",
    )
    parser.add_argument("--force", action="store_true", help="Reprocess even if already 'matched' (never overwrites 'audited').")
    parser.add_argument("--no-cv", action="store_true", help="Disable OpenCV analysis and run ASR-only fallback.")
    parser.add_argument("--coarse-step", type=int, default=5, help="Coarse CV sampling step in seconds.")
    parser.add_argument("--workers", type=int, default=1, help="Parallel CV scan workers (SQLite writes stay single-threaded).")
    args = parser.parse_args()

    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        game_index = load_game_bitboard_index(conn)
        print(f"Loaded bitboard trajectories for {len(game_index)} Chess.com games.", flush=True)

        if args.all_pending:
            if args.force:
                target_rows = conn.execute(
                    """
                    SELECT video_id, episode_label, chapters_json FROM episodes
                    WHERE processing_status != 'audited'
                    ORDER BY COALESCE(episode_number, 9999), published_at
                    """
                ).fetchall()
            else:
                target_rows = conn.execute(
                    """
                    SELECT video_id, episode_label, chapters_json FROM episodes
                    WHERE processing_status NOT IN ('matched', 'audited')
                    ORDER BY COALESCE(episode_number, 9999), published_at
                    """
                ).fetchall()
        else:
            placeholders = ",".join("?" for _ in args.videos)
            rows_map = {
                r[0]: r
                for r in conn.execute(
                    f"SELECT video_id, episode_label, chapters_json, processing_status FROM episodes WHERE video_id IN ({placeholders})",
                    args.videos,
                ).fetchall()
            }
            target_rows = []
            for vid in args.videos:
                r = rows_map.get(vid)
                if not r:
                    raise ValueError(f"Unknown video_id: {vid}")
                if r[3] == "audited" and not args.force:
                    print(f"Skipping already audited episode {vid}", flush=True)
                    continue
                target_rows.append((r[0], r[1], r[2]))

        print(f"Queued {len(target_rows)} episode(s) for processing (workers={args.workers}).", flush=True)
        if not target_rows:
            return

        if args.workers > 1 and not args.no_cv and len(target_rows) > 1:
            work_items = []
            label_by_vid = {}
            for vid, lbl, ch_json in target_rows:
                chs = json.loads(ch_json) if ch_json else []
                ch_starts = [int(c["start_time"]) for c in chs if "start_time" in c]
                work_items.append((vid, ch_starts, args.coarse_step))
                label_by_vid[vid] = lbl or vid

            done_cnt = 0
            with ProcessPoolExecutor(max_workers=args.workers) as pool:
                futs = {pool.submit(_scan_worker, item): item[0] for item in work_items}
                for fut in as_completed(futs):
                    vid, segs, cv_err = fut.result()
                    done_cnt += 1
                    res = process_episode(
                        conn,
                        vid,
                        game_index,
                        use_cv=True,
                        coarse_step_sec=args.coarse_step,
                        precomputed_cv=(segs, cv_err),
                    )
                    n_app = len(res["appearances"])
                    n_m = sum(1 for a in res["appearances"] if a.get("game_uid"))
                    n_nf = sum(1 for a in res["appearances"] if a["appearance_type"] == "played" and not a.get("game_uid"))
                    print(
                        f"[{done_cnt:02d}/{len(target_rows)}] {label_by_vid[vid]:>4s} ({vid}) | mode={res['mode']} | app={n_app} matched={n_m} not_found={n_nf}",
                        flush=True,
                    )
        else:
            for idx, (vid, lbl, _) in enumerate(target_rows, start=1):
                print(f"\n=== [{idx}/{len(target_rows)}] Processing {lbl or ''} ({vid}) ===", flush=True)
                res = process_episode(
                    conn,
                    vid,
                    game_index,
                    use_cv=not args.no_cv,
                    coarse_step_sec=args.coarse_step,
                )
                n_app = len(res["appearances"])
                n_m = sum(1 for a in res["appearances"] if a.get("game_uid"))
                print(f"DONE {vid}: mode={res['mode']} appearances={n_app} matched={n_m}", flush=True)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
