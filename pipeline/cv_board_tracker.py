"""Adaptive chessboard detector and occupancy-mask tracker for Slowkaru videos.

Design principles:
- Zero hardcoded coordinates: detects the 8x8 grid dynamically per frame/layout,
  supporting shifted/resized boards (e.g. Ep. #38 with ads) and slightly clipped
  outer borders (e.g. Ep. #23).
- Arrow/highlight resilience: ignores saturated annotations (Hikaru's red/orange/
  green arrows and yellow move highlights) when classifying piece occupancy and
  piece color (white vs black).
- Two-stage temporal sampling: coarse sweep across the entire video followed by
  1 fps refinement around game starts, first moves, game ends, and Game Review
  transitions.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import chess
import cv2
import numpy as np

VIDEOS_DIR = Path("data/frames/videos")
VIDEOS_DIR.mkdir(parents=True, exist_ok=True)

# Standard chess starting bitboards
INIT_WHITE_MASK = int(chess.Board().occupied_co[chess.WHITE])  # ranks 1-2: 0x000000000000FFFF
INIT_BLACK_MASK = int(chess.Board().occupied_co[chess.BLACK])  # ranks 7-8: 0xFFFF000000000000


class VideoAccessError(RuntimeError):
    """Raised when video stream/file cannot be legally downloaded or opened."""


@dataclass
class BoardGrid:
    x0: float
    y0: float
    sq: float
    score: float
    light_rgb: tuple[float, float, float]
    dark_rgb: tuple[float, float, float]
    clipped_edges: list[str] = field(default_factory=list)

    @property
    def width(self) -> float:
        return self.sq * 8.0

    @property
    def height(self) -> float:
        return self.sq * 8.0


@dataclass
class FrameObservation:
    sec: int
    board_present: bool
    grid: BoardGrid | None = None
    # Screen-space 64-bit masks: bit (r * 8 + c) where r=0 is top row, c=0 is left col
    screen_white: int = 0
    screen_black: int = 0
    piece_count: int = 0
    init_orientation: str | None = None  # 'white' or 'black' if near starting position
    init_hamming: int = 64


@dataclass
class DetectedGameSegment:
    segment_index: int
    orientation: str  # 'white' or 'black'
    game_start_sec: int
    first_move_sec: int | None
    game_end_sec: int | None
    analysis_start_sec: int | None
    analysis_end_sec: int | None
    is_aborted: bool
    max_departures_from_init: int
    # Sampled (sec, white_bitboard, black_bitboard) in standard chess square indexing
    observations: list[tuple[int, int, int]] = field(default_factory=list)
    grid_clipped_edges: list[str] = field(default_factory=list)
    notes: str = ""


def popcount(x: int) -> int:
    return x.bit_count()


def mask_hamming(w1: int, b1: int, w2: int, b2: int) -> int:
    return (w1 ^ w2).bit_count() + (b1 ^ b2).bit_count()


def screen_to_chess_masks(screen_w: int, screen_b: int, orientation: str) -> tuple[int, int]:
    """Convert screen-space bitmasks (r=0 top, c=0 left) to python-chess bitboards."""
    w_out = 0
    b_out = 0
    for r in range(8):
        for c in range(8):
            s_bit = 1 << (r * 8 + c)
            if orientation == "white":
                sq = (7 - r) * 8 + c
            else:
                sq = r * 8 + (7 - c)
            c_bit = 1 << sq
            if screen_w & s_bit:
                w_out |= c_bit
            elif screen_b & s_bit:
                b_out |= c_bit
    return w_out, b_out


def infer_rough_orientation(screen_w: int, screen_b: int) -> str | None:
    """Infer board orientation from piece distribution on top 3 vs bottom 3 ranks."""
    top_w = sum(1 for r in range(3) for c in range(8) if screen_w & (1 << (r * 8 + c)))
    bot_w = sum(1 for r in range(5, 8) for c in range(8) if screen_w & (1 << (r * 8 + c)))
    top_b = sum(1 for r in range(3) for c in range(8) if screen_b & (1 << (r * 8 + c)))
    bot_b = sum(1 for r in range(5, 8) for c in range(8) if screen_b & (1 << (r * 8 + c)))
    if bot_w >= 8 and top_b >= 8 and bot_w > top_w + 4 and top_b > bot_b + 4:
        return "white"
    if top_w >= 8 and bot_b >= 8 and top_w > bot_w + 4 and bot_b > top_b + 4:
        return "black"
    return None


def check_initial_position(screen_w: int, screen_b: int) -> tuple[str | None, int]:
    """Check distance to standard starting position (ply 0) for both orientations.

    Ply 1 already has Hamming distance >= 2 and ply 2 has >= 4, so requiring err <= 2
    prevents mid-opening positions (1.e4 e5 ...) from falsely triggering new game starts.
    """
    w_as_w, b_as_w = screen_to_chess_masks(screen_w, screen_b, "white")
    err_w = mask_hamming(w_as_w, b_as_w, INIT_WHITE_MASK, INIT_BLACK_MASK)

    w_as_b, b_as_b = screen_to_chess_masks(screen_w, screen_b, "black")
    err_b = mask_hamming(w_as_b, b_as_b, INIT_WHITE_MASK, INIT_BLACK_MASK)

    if err_w <= err_b:
        return ("white" if err_w <= 2 else None), err_w
    return ("black" if err_b <= 2 else None), err_b


def download_video_lowres(
    video_id: str,
    out_dir: Path = VIDEOS_DIR,
    max_height: int = 480,
) -> Path:
    """Download a compact low-resolution video for local OpenCV analysis, caching on disk."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for ext in ("mp4", "mkv", "webm"):
        existing = out_dir / f"{video_id}.{ext}"
        if existing.exists() and existing.stat().st_size > 100_000:
            return existing

    out_tmpl = str(out_dir / f"{video_id}.%(ext)s")
    url = f"https://www.youtube.com/watch?v={video_id}"
    fmt = f"bestvideo[height<={max_height}][ext=mp4]/bestvideo[height<={max_height}]/best[height<={max_height}]"
    cmd = [
        "yt-dlp",
        "--no-warnings",
        "-f", fmt,
        "-o", out_tmpl,
        url,
    ]
    last_msg = ""
    for attempt in (1, 2):
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0:
            break
        err = (res.stderr or "").strip().splitlines()
        last_msg = err[-1] if err else f"yt-dlp exited with {res.returncode}"
        if attempt == 1:
            import time
            time.sleep(5)
    else:
        raise VideoAccessError(f"Cannot download video {video_id}: {last_msg}")

    for ext in ("mp4", "mkv", "webm"):
        candidate = out_dir / f"{video_id}.{ext}"
        if candidate.exists() and candidate.stat().st_size > 100_000:
            return candidate
    raise VideoAccessError(f"yt-dlp succeeded but no video file found for {video_id}")


def _comb_peak_positions(profile: np.ndarray, sq: float, n_teeth: int = 7) -> list[tuple[float, float]]:
    """Find best origin x0 where grid lines x0 + k*sq (k=0..8) align with peaks."""
    n = len(profile)
    # Allow x0 slightly negative (up to -0.45*sq) for cropped outer edges like Ep. #23
    min_x0 = int(round(-0.45 * sq))
    max_x0 = int(round(n - (n_teeth + 0.55) * sq))
    if max_x0 <= min_x0:
        return []

    xs = np.arange(min_x0, max_x0 + 1, dtype=np.float32)
    scores = np.zeros_like(xs)
    weights = [(0, 0.65)] + [(k, 1.0) for k in range(1, n_teeth + 1)] + [(n_teeth + 1, 0.65)]
    for k, wt in weights:
        idx = np.rint(xs + k * sq).astype(np.int32)
        valid = (idx >= 0) & (idx < n)
        scores[valid] += wt * profile[idx[valid]]
        idx_l = np.clip(idx - 1, 0, n - 1)
        idx_r = np.clip(idx + 1, 0, n - 1)
        scores[valid] += wt * 0.30 * (profile[idx_l[valid]] + profile[idx_r[valid]])

    # Return top 3 separated peaks
    order = np.argsort(scores)[::-1]
    peaks: list[tuple[float, float]] = []
    for i in order:
        x0_cand = float(xs[i])
        if all(abs(x0_cand - p[1]) > sq * 0.5 for p in peaks):
            peaks.append((float(scores[i]), x0_cand))
            if len(peaks) >= 3:
                break
    return peaks


def _score_checkerboard_candidate(
    frame_rgb: np.ndarray,
    x0: float,
    y0: float,
    sq: float,
) -> BoardGrid | None:
    """Validate candidate (x0, y0, sq) via 8x8 alternating square-color parity."""
    h, w, _ = frame_rgb.shape
    light_samples = []
    dark_samples = []
    patch_map: dict[tuple[int, int], np.ndarray] = {}

    for r in range(8):
        for c in range(8):
            # Sample clean corner of each square:
            # - Usually top-right [0.74..0.92, 0.08..0.24] (avoids Chess.com rank/file labels)
            # - On col 7 (rightmost), sample top-left [0.08..0.26, 0.08..0.24] so overlay frames
            #   clipping the right edge of the h-file (e.g. Ep. #23) still sample board interior!
            # - On row 0 (top), shift slightly inward vertically [0.16..0.32] for top-edge clipping.
            cx_lo, cx_hi = (0.08, 0.26) if c == 7 else (0.74, 0.92)
            cy_lo, cy_hi = (0.16, 0.32) if r == 0 else (0.08, 0.24)
            sx1 = int(round(x0 + (c + cx_lo) * sq))
            sx2 = int(round(x0 + (c + cx_hi) * sq))
            sy1 = int(round(y0 + (r + cy_lo) * sq))
            sy2 = int(round(y0 + (r + cy_hi) * sq))
            if sx1 < 0 or sy1 < 0 or sx2 > w or sy2 > h or sx2 <= sx1 or sy2 <= sy1:
                continue
            patch = frame_rgb[sy1:sy2, sx1:sx2]
            med = np.median(patch.reshape(-1, 3), axis=0)
            patch_map[(r, c)] = med
            if (r + c) % 2 == 0:
                light_samples.append(med)
            else:
                dark_samples.append(med)

    if len(light_samples) < 20 or len(dark_samples) < 20:
        return None

    light_rgb = np.median(np.array(light_samples), axis=0)
    dark_rgb = np.median(np.array(dark_samples), axis=0)
    sep = float(np.linalg.norm(light_rgb - dark_rgb))
    if sep < 28.0:
        return None

    # Light squares should actually be brighter than dark squares
    l_lum = float(0.299 * light_rgb[0] + 0.587 * light_rgb[1] + 0.114 * light_rgb[2])
    d_lum = float(0.299 * dark_rgb[0] + 0.587 * dark_rgb[1] + 0.114 * dark_rgb[2])
    if l_lum <= d_lum + 12.0:
        return None

    # Check how many squares match their expected parity color AND enforce full 8x8 border coverage
    good = 0
    strict_good = 0
    row_good = [0] * 8
    col_good = [0] * 8
    row_seen = [0] * 8
    col_seen = [0] * 8
    for (r, c), med in patch_map.items():
        row_seen[r] += 1
        col_seen[c] += 1
        dl = float(np.linalg.norm(med - light_rgb))
        dd = float(np.linalg.norm(med - dark_rgb))
        matched = False
        if (r + c) % 2 == 0:
            if dl < dd and dl < max(55.0, sep * 0.75):
                matched = True
            if dl < 22.0:
                strict_good += 1
        else:
            if dd < dl and dd < max(55.0, sep * 0.75):
                matched = True
            if dd < 22.0:
                strict_good += 1
        if matched:
            good += 1
            row_good[r] += 1
            col_good[c] += 1

    # Reject +/-1 square shifted grids: every visible row/col must actually contain checkerboard squares
    for r in range(8):
        if row_seen[r] >= 4 and row_good[r] < max(3, row_seen[r] // 2):
            return None
    for c in range(8):
        if col_seen[c] >= 4 and col_good[c] < max(3, col_seen[c] // 2):
            return None

    total = len(patch_map)
    parity_ratio = good / 64.0
    strict_ratio = strict_good / float(total)
    if parity_ratio < 0.70 or strict_ratio < 0.50:
        return None

    clipped: list[str] = []
    if x0 < -2.0:
        clipped.append("left")
    if y0 < -2.0:
        clipped.append("top")
    if x0 + 8.0 * sq > w + 2.0:
        clipped.append("right")
    if y0 + 8.0 * sq > h + 2.0:
        clipped.append("bottom")

    score = parity_ratio * 0.6 + strict_ratio * 0.4
    return BoardGrid(
        x0=x0,
        y0=y0,
        sq=sq,
        score=score,
        light_rgb=(float(light_rgb[0]), float(light_rgb[1]), float(light_rgb[2])),
        dark_rgb=(float(dark_rgb[0]), float(dark_rgb[1]), float(dark_rgb[2])),
        clipped_edges=clipped,
    )


def detect_board_grid(frame_bgr: np.ndarray, hint_grid: BoardGrid | None = None) -> BoardGrid | None:
    """Dynamically locate the 8x8 Chess.com board in a frame."""
    frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)

    # Fast path: validate hint_grid first if provided (huge speedup when layout is stable)
    if hint_grid is not None:
        validated = _score_checkerboard_candidate(frame_rgb, hint_grid.x0, hint_grid.y0, hint_grid.sq)
        if validated is not None and validated.score >= 0.80:
            return validated

    h, w, _ = frame_rgb.shape
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)

    # Vertical edges for vertical grid lines; horizontal edges for horizontal grid lines
    gx = np.abs(cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3))
    gy = np.abs(cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3))

    # Clip extreme outlier edges (e.g. bright UI text) so periodic checkerboard edges stand out
    px = np.mean(np.minimum(gx, 80.0), axis=0)
    py = np.mean(np.minimum(gy, 80.0), axis=1)

    min_sq = max(18.0, 0.055 * h)
    max_sq = min(0.135 * h, w / 8.0)

    # Coarse search over square size sq
    sq_candidates: list[tuple[float, float, float, float]] = []
    for sq in np.arange(min_sq, max_sq + 0.1, 1.0):
        x_peaks = _comb_peak_positions(px, float(sq))
        y_peaks = _comb_peak_positions(py, float(sq))
        if not x_peaks or not y_peaks:
            continue
        for xs, x0 in x_peaks:
            for ys, y0 in y_peaks:
                sq_candidates.append((xs + ys, float(x0), float(y0), float(sq)))

    sq_candidates.sort(key=lambda t: t[0], reverse=True)

    best_grid: BoardGrid | None = None
    best_combined = -1.0

    # Evaluate top 40 gradient peaks with checkerboard color parity
    checked: list[tuple[float, float, float]] = []
    for comb_score, x0, y0, sq in sq_candidates[:60]:
        if any(abs(x0 - cx) < 3 and abs(y0 - cy) < 3 and abs(sq - cs) < 1.5 for cx, cy, cs in checked):
            continue
        checked.append((x0, y0, sq))
        cand = _score_checkerboard_candidate(frame_rgb, x0, y0, sq)
        if cand is not None:
            combined = cand.score * (1.0 + 0.001 * comb_score)
            if combined > best_combined:
                best_combined = combined
                best_grid = cand
            if len(checked) >= 25 and best_grid and best_grid.score > 0.92:
                break

    if best_grid is None:
        return None

    # Local subpixel refinement around best_grid
    bx, by, bs = best_grid.x0, best_grid.y0, best_grid.sq
    best_grad = -1.0
    for dsq in (-0.5, -0.25, 0.0, 0.25, 0.5):
        sq_try = bs + dsq
        for dx in (-1.0, 0.0, 1.0):
            for dy in (-1.0, 0.0, 1.0):
                x_try = bx + dx
                y_try = by + dy
                g_sum = 0.0
                for k in range(1, 8):
                    ix = int(round(x_try + k * sq_try))
                    iy = int(round(y_try + k * sq_try))
                    if 0 <= ix < w:
                        g_sum += float(px[ix])
                    if 0 <= iy < h:
                        g_sum += float(py[iy])
                if g_sum > best_grad:
                    refined = _score_checkerboard_candidate(frame_rgb, x_try, y_try, sq_try)
                    if refined is not None and refined.score >= best_grid.score - 0.03:
                        best_grad = g_sum
                        best_grid = refined

    return best_grid


def classify_board_occupancy(frame_bgr: np.ndarray, grid: BoardGrid) -> tuple[int, int, int]:
    """Return (screen_white_mask, screen_black_mask, piece_count) in screen coordinates."""
    h, w, _ = frame_bgr.shape
    frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB).astype(np.float32)
    frame_hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    sobel_x = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    sobel_y = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    grad_mag = np.hypot(sobel_x, sobel_y)

    light_rgb = np.array(grid.light_rgb, dtype=np.float32)
    dark_rgb = np.array(grid.dark_rgb, dtype=np.float32)

    screen_w = 0
    screen_b = 0
    count = 0

    for r in range(8):
        for c in range(8):
            sq_x1 = grid.x0 + c * grid.sq
            sq_y1 = grid.y0 + r * grid.sq

            # Inner region for occupancy detection (avoids grid borders and corner labels)
            ix1 = max(0, int(round(sq_x1 + 0.18 * grid.sq)))
            ix2 = min(w, int(round(sq_x1 + 0.82 * grid.sq)))
            iy1 = max(0, int(round(sq_y1 + 0.16 * grid.sq)))
            iy2 = min(h, int(round(sq_y1 + 0.86 * grid.sq)))
            if ix2 - ix1 < 4 or iy2 - iy1 < 4:
                continue

            # Estimate this square's background color from its clean corner
            cx_lo, cx_hi = (0.08, 0.26) if c == 7 else (0.74, 0.92)
            cy_lo, cy_hi = (0.16, 0.32) if r == 0 else (0.08, 0.24)
            cx1 = max(0, int(round(sq_x1 + cx_lo * grid.sq)))
            cx2 = min(w, int(round(sq_x1 + cx_hi * grid.sq)))
            cy1 = max(0, int(round(sq_y1 + cy_lo * grid.sq)))
            cy2 = min(h, int(round(sq_y1 + cy_hi * grid.sq)))
            expected_bg = light_rgb if (r + c) % 2 == 0 else dark_rgb
            if cx2 > cx1 and cy2 > cy1:
                bg_rgb = np.median(frame_rgb[cy1:cy2, cx1:cx2].reshape(-1, 3), axis=0)
            else:
                bg_rgb = expected_bg

            patch_rgb = frame_rgb[iy1:iy2, ix1:ix2]
            patch_hsv = frame_hsv[iy1:iy2, ix1:ix2]
            patch_gray = gray[iy1:iy2, ix1:ix2]
            patch_grad = grad_mag[iy1:iy2, ix1:ix2]

            sat = patch_hsv[:, :, 1]
            # Distance from local square background
            rgb_dist = np.linalg.norm(patch_rgb - bg_rgb[None, None, :], axis=2)

            # Achromatic pixels (chess pieces are near-grayscale; arrows/highlights are saturated)
            achrom = sat < 85
            fg_achrom = achrom & (rgb_dist > 30.0)
            fg_frac = float(np.mean(fg_achrom))
            edge_frac = float(np.mean((patch_grad > 55.0) & achrom))

            # Dark outline pixels are present on BOTH white and black pieces
            dark_outline_frac = float(np.mean((patch_gray < 110.0) & (rgb_dist > 25.0) & achrom))

            # Occupied check: combines foreground fraction, edge density, and dark outline
            occupied = (
                (fg_frac >= 0.075 and edge_frac >= 0.05)
                or (fg_frac >= 0.14)
                or (dark_outline_frac >= 0.06 and edge_frac >= 0.07)
            )
            if not occupied:
                continue

            # Piece color classification using central core luminance of achromatic pixels
            kx1 = max(0, int(round(sq_x1 + 0.28 * grid.sq)))
            kx2 = min(w, int(round(sq_x1 + 0.72 * grid.sq)))
            ky1 = max(0, int(round(sq_y1 + 0.26 * grid.sq)))
            ky2 = min(h, int(round(sq_y1 + 0.76 * grid.sq)))
            if kx2 <= kx1 or ky2 <= ky1:
                continue

            core_gray = gray[ky1:ky2, kx1:kx2]
            core_sat = frame_hsv[ky1:ky2, kx1:kx2, 1]
            core_rgb = frame_rgb[ky1:ky2, kx1:kx2]
            core_dist = np.linalg.norm(core_rgb - bg_rgb[None, None, :], axis=2)

            # White piece interior: bright low-saturation pixels (L > 180, S < 60)
            # Black piece interior: dark low-saturation pixels (L < 105, S < 80)
            white_body_frac = float(np.mean((core_gray > 180.0) & (core_sat < 65)))
            black_body_frac = float(np.mean((core_gray < 105.0) & (core_sat < 85)))

            # Guard against light empty square falsely passing occupied due to a thin artifact:
            # On a light square, bg itself has core_gray > 180, so check fg pixels vs dark pixels
            is_light_sq = (r + c) % 2 == 0
            if is_light_sq:
                # On a light square, a BLACK piece has very high black_body_frac (> 0.25)
                # while a WHITE piece has a dark outline (black_body_frac ~ 0.04..0.18) and bright white core (> 235)
                very_bright_frac = float(np.mean((core_gray > 230.0) & (core_sat < 40)))
                if black_body_frac >= 0.24:
                    is_white = False
                elif very_bright_frac >= 0.12 or white_body_frac > black_body_frac * 1.4:
                    is_white = True
                else:
                    # Fallback on foreground luminance
                    fg_lums = core_gray[core_dist > 30.0]
                    is_white = bool(np.percentile(fg_lums, 75) > 155.0) if fg_lums.size > 0 else False
            else:
                # On a dark square, white pieces stand out unmistakably with bright core pixels
                if white_body_frac >= 0.14:
                    is_white = True
                elif black_body_frac >= 0.20:
                    is_white = False
                else:
                    fg_lums = core_gray[core_dist > 30.0]
                    is_white = bool(np.percentile(fg_lums, 75) > 155.0) if fg_lums.size > 0 else False

            bit = 1 << (r * 8 + c)
            if is_white:
                screen_w |= bit
            else:
                screen_b |= bit
            count += 1

    return screen_w, screen_b, count


def read_frame_at_sec(cap: cv2.VideoCapture, sec: float) -> np.ndarray | None:
    cap.set(cv2.CAP_PROP_POS_MSEC, sec * 1000.0)
    ok, frame = cap.read()
    return frame if ok and frame is not None else None


def observe_sec(cap: cv2.VideoCapture, sec: int, hint_grid: BoardGrid | None = None) -> FrameObservation:
    frame = read_frame_at_sec(cap, float(sec))
    if frame is None:
        return FrameObservation(sec=sec, board_present=False)
    grid = detect_board_grid(frame, hint_grid=hint_grid)
    if grid is None:
        return FrameObservation(sec=sec, board_present=False)
    sw, sb, cnt = classify_board_occupancy(frame, grid)
    orient, err = check_initial_position(sw, sb)
    return FrameObservation(
        sec=sec,
        board_present=True,
        grid=grid,
        screen_white=sw,
        screen_black=sb,
        piece_count=cnt,
        init_orientation=orient,
        init_hamming=err,
    )


def scan_video_for_games(
    video_path: Path,
    coarse_step_sec: int = 5,
    extra_probe_secs: list[int] | None = None,
) -> tuple[list[DetectedGameSegment], list[FrameObservation]]:
    """Run two-stage adaptive CV scan (coarse sweep + 1 fps boundary refinement)."""
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise VideoAccessError(f"OpenCV cannot open {video_path}")

    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0.0
        duration_sec = int(frame_count / fps) if fps > 0 else 0
        if duration_sec <= 0:
            raise VideoAccessError(f"Invalid video duration for {video_path}")

        # Stage 1: Coarse sweep across entire video
        probe_set = set(range(0, duration_sec, coarse_step_sec))
        if extra_probe_secs:
            for s in extra_probe_secs:
                if 0 <= s < duration_sec:
                    probe_set.add(s)
        probe_secs = sorted(probe_set)

        coarse_obs: list[FrameObservation] = []
        hint_grid: BoardGrid | None = None
        for sec in probe_secs:
            obs = observe_sec(cap, sec, hint_grid=hint_grid)
            if obs.board_present and obs.grid is not None:
                hint_grid = obs.grid
            coarse_obs.append(obs)

        # Identify candidate game starts from coarse sweep:
        # A new game starts whenever we enter an initial-position state (init_hamming <= 6)
        # after either (a) start of video, (b) non-initial board with >= 6 departures,
        # (c) board absence, or (d) orientation flip.
        candidate_starts: list[tuple[int, str, BoardGrid | None]] = []
        in_init_run = False
        prev_board_present = False
        last_orient: str | None = None
        departures_since_start = 0
        min_pieces_since_start = 32

        for i_obs, obs in enumerate(coarse_obs):
            if not obs.board_present:
                in_init_run = False
                prev_board_present = False
                continue

            prev_sec = coarse_obs[i_obs - 1].sec if i_obs > 0 else max(0, obs.sec - coarse_step_sec)

            # 1) Board just appeared after being absent (e.g. intro animation cut straight into move 1-2
            # like Ep. #23 at 51s): probe [obs.sec - 2 .. obs.sec + 4] at 1 fps.
            if not prev_board_present:
                prev_board_present = True
                probe_best: FrameObservation | None = None
                probe_grid = obs.grid
                for ps in range(max(0, obs.sec - 2), min(duration_sec, obs.sec + 5)):
                    pfo = observe_sec(cap, ps, hint_grid=probe_grid)
                    if pfo.board_present and pfo.grid is not None:
                        probe_grid = pfo.grid
                        if probe_best is None or pfo.init_hamming < probe_best.init_hamming:
                            probe_best = pfo
                if probe_best is not None and probe_best.init_hamming <= 6:
                    w_w, b_w = screen_to_chess_masks(probe_best.screen_white, probe_best.screen_black, "white")
                    w_b, b_b = screen_to_chess_masks(probe_best.screen_white, probe_best.screen_black, "black")
                    ew = mask_hamming(w_w, b_w, INIT_WHITE_MASK, INIT_BLACK_MASK)
                    eb = mask_hamming(w_b, b_b, INIT_WHITE_MASK, INIT_BLACK_MASK)
                    p_ori = "white" if ew <= eb else "black"
                    candidate_starts.append((probe_best.sec, p_ori, probe_best.grid))
                    in_init_run = True
                    last_orient = p_ori
                    departures_since_start = 0
                    min_pieces_since_start = 32
                    continue

            # 2) Orientation flip (e.g. idle White lobby -> Black game with immediate 1.e4, Ep. #58 / #64)
            # or physical piece-count reset (chess games cannot regain captured pieces back to >=30, Ep. #22 / #24)
            rough_ori = infer_rough_orientation(obs.screen_white, obs.screen_black)
            orient_flipped = (
                last_orient is not None
                and rough_ori is not None
                and rough_ori != last_orient
            )
            piece_reset = (
                min_pieces_since_start <= 27
                and obs.piece_count >= 30
                and obs.init_hamming <= 10
            )
            if orient_flipped or piece_reset:
                probe_best = None
                probe_grid = obs.grid
                for ps in range(max(0, prev_sec), min(duration_sec, obs.sec + 3)):
                    pfo = observe_sec(cap, ps, hint_grid=probe_grid)
                    if pfo.board_present and pfo.grid is not None:
                        probe_grid = pfo.grid
                        p_rough = infer_rough_orientation(pfo.screen_white, pfo.screen_black)
                        if orient_flipped and p_rough != rough_ori:
                            continue
                        if probe_best is None or pfo.init_hamming < probe_best.init_hamming:
                            probe_best = pfo
                if probe_best is not None and probe_best.init_hamming <= 10:
                    target_ori = rough_ori or probe_best.init_orientation
                    if target_ori is None:
                        w_w, b_w = screen_to_chess_masks(probe_best.screen_white, probe_best.screen_black, "white")
                        w_b, b_b = screen_to_chess_masks(probe_best.screen_white, probe_best.screen_black, "black")
                        target_ori = (
                            "white"
                            if mask_hamming(w_w, b_w, INIT_WHITE_MASK, INIT_BLACK_MASK)
                            <= mask_hamming(w_b, b_b, INIT_WHITE_MASK, INIT_BLACK_MASK)
                            else "black"
                        )
                    candidate_starts.append((probe_best.sec, target_ori, probe_best.grid))
                    in_init_run = True
                    last_orient = target_ori
                    departures_since_start = 0
                    min_pieces_since_start = 32
                    continue

            is_init = (obs.init_orientation is not None and obs.init_hamming <= 2) or (
                obs.init_hamming <= 4 and departures_since_start >= 16
            )
            if is_init:
                init_ori = obs.init_orientation
                if init_ori is None:
                    w_w, b_w = screen_to_chess_masks(obs.screen_white, obs.screen_black, "white")
                    w_b, b_b = screen_to_chess_masks(obs.screen_white, obs.screen_black, "black")
                    ew = mask_hamming(w_w, b_w, INIT_WHITE_MASK, INIT_BLACK_MASK)
                    eb = mask_hamming(w_b, b_b, INIT_WHITE_MASK, INIT_BLACK_MASK)
                    init_ori = "white" if ew <= eb else "black"
                if (
                    not in_init_run
                    or (last_orient is not None and init_ori != last_orient)
                    or departures_since_start >= 10
                ):
                    candidate_starts.append((obs.sec, init_ori, obs.grid))
                    in_init_run = True
                    last_orient = init_ori
                    departures_since_start = 0
                    min_pieces_since_start = 32
            else:
                in_init_run = False
                if obs.piece_count < min_pieces_since_start and obs.piece_count >= 4:
                    min_pieces_since_start = obs.piece_count
                if last_orient is not None:
                    cw, cb = screen_to_chess_masks(obs.screen_white, obs.screen_black, last_orient)
                    dep = mask_hamming(cw, cb, INIT_WHITE_MASK, INIT_BLACK_MASK)
                    if dep > departures_since_start:
                        departures_since_start = dep

        # Merge candidate starts that are too close (< 18s apart with same orientation)
        # unless a real game was played in between
        merged_starts: list[tuple[int, str, BoardGrid | None]] = []
        for st_sec, orient, gr in candidate_starts:
            if not merged_starts:
                merged_starts.append((st_sec, orient, gr))
                continue
            prev_sec, prev_orient, _ = merged_starts[-1]
            if st_sec - prev_sec < 18 and orient == prev_orient:
                continue
            merged_starts.append((st_sec, orient, gr))

        # Stage 2: 1 fps refinement around each candidate start & sample game trajectory
        segments: list[DetectedGameSegment] = []
        for idx, (approx_start, orient, seed_grid) in enumerate(merged_starts):
            next_start = merged_starts[idx + 1][0] if idx + 1 < len(merged_starts) else duration_sec

            # Walk backward at 1 fps from approx_start to find exact game_start_sec
            refine_lo = max(0, approx_start - coarse_step_sec - 4)
            game_start_sec = approx_start
            cur_grid = seed_grid

            fine_start_obs: list[FrameObservation] = []
            for s in range(refine_lo, min(next_start, approx_start + 35)):
                fo = observe_sec(cap, s, hint_grid=cur_grid)
                if fo.board_present and fo.grid is not None:
                    cur_grid = fo.grid
                fine_start_obs.append(fo)

            # Exact game_start_sec: first frame near initial position (err <= 2)
            for fo in fine_start_obs:
                if fo.board_present and fo.init_orientation == orient and fo.init_hamming <= 2:
                    game_start_sec = fo.sec
                    break

            # Exact first_move_sec: first frame AFTER game_start_sec where board departs from
            # starting position by >= 2 bits (one piece moved: source emptied + target filled)
            # and stays departed on the next frame.
            first_move_sec: int | None = None
            max_search_first = min(next_start, game_start_sec + 90)
            fine_by_sec = {fo.sec: fo for fo in fine_start_obs}
            for s in range(game_start_sec + 1, max_search_first):
                fo = fine_by_sec.get(s)
                if fo is None:
                    fo = observe_sec(cap, s, hint_grid=cur_grid)
                    if fo.board_present and fo.grid is not None:
                        cur_grid = fo.grid
                    fine_by_sec[s] = fo
                if not fo.board_present:
                    continue
                cw, cb = screen_to_chess_masks(fo.screen_white, fo.screen_black, orient)
                dep = mask_hamming(cw, cb, INIT_WHITE_MASK, INIT_BLACK_MASK)
                if 2 <= dep <= 10:
                    # Confirm persistence at s+1 to filter mouse drag/animation glitches
                    fo_next = fine_by_sec.get(s + 1)
                    if fo_next is None and s + 1 < max_search_first:
                        fo_next = observe_sec(cap, s + 1, hint_grid=cur_grid)
                        fine_by_sec[s + 1] = fo_next
                    if fo_next and fo_next.board_present:
                        cw2, cb2 = screen_to_chess_masks(fo_next.screen_white, fo_next.screen_black, orient)
                        dep2 = mask_hamming(cw2, cb2, INIT_WHITE_MASK, INIT_BLACK_MASK)
                        if dep2 >= 2:
                            first_move_sec = s
                            break

            # Collect occupancy observations across [game_start_sec, next_start)
            # Step every 4s (fast) and detect end-of-game / analysis return-to-init
            obs_samples: list[tuple[int, int, int]] = []
            max_dep = 0
            game_end_sec: int | None = None
            analysis_start_sec: int | None = None
            analysis_end_sec: int | None = None

            # Track peak departure and detect if the board suddenly resets to an earlier
            # position (low piece departure again) -> Game Review!
            sample_start = first_move_sec if first_move_sec is not None else game_start_sec + 1
            sample_end = max(sample_start, next_start - 3)
            prev_cw, prev_cb = INIT_WHITE_MASK, INIT_BLACK_MASK
            static_since: int | None = None
            in_analysis = False

            for s in range(sample_start, sample_end, 4):
                fo = fine_by_sec.get(s)
                if fo is None:
                    fo = observe_sec(cap, s, hint_grid=cur_grid)
                    if fo.board_present and fo.grid is not None:
                        cur_grid = fo.grid
                if not fo.board_present:
                    continue

                cw, cb = screen_to_chess_masks(fo.screen_white, fo.screen_black, orient)
                dep = mask_hamming(cw, cb, INIT_WHITE_MASK, INIT_BLACK_MASK)
                if dep > max_dep:
                    max_dep = dep

                # Detect transition from mid/endgame (max_dep >= 14) back to opening/start (dep <= 6)
                if not in_analysis and max_dep >= 14 and dep <= 6 and (s - sample_start) >= 45:
                    # Refine exact analysis_start_sec at 1 fps in [s - 4, s]
                    in_analysis = True
                    analysis_start_sec = s
                    for rs in range(max(sample_start, s - 4), s + 1):
                        rfo = observe_sec(cap, rs, hint_grid=cur_grid)
                        if rfo.board_present:
                            rcw, rcb = screen_to_chess_masks(rfo.screen_white, rfo.screen_black, orient)
                            if mask_hamming(rcw, rcb, INIT_WHITE_MASK, INIT_BLACK_MASK) <= 6:
                                analysis_start_sec = rs
                                break
                    if game_end_sec is None:
                        game_end_sec = static_since if static_since is not None else max(sample_start, analysis_start_sec - 5)
                    continue

                if in_analysis:
                    analysis_end_sec = s
                    continue

                # Track if board stays static (potential end of game)
                if mask_hamming(cw, cb, prev_cw, prev_cb) <= 1:
                    if static_since is None:
                        static_since = s
                else:
                    static_since = None
                    prev_cw, prev_cb = cw, cb

                if dep >= 4:
                    obs_samples.append((s, cw, cb))

            if game_end_sec is None and obs_samples:
                game_end_sec = static_since if static_since is not None else obs_samples[-1][0]

            # Aborted game filter: never reached real play (no first_move_sec or max_dep < 6)
            is_aborted = first_move_sec is None or max_dep < 6 or len(obs_samples) < 2

            segments.append(
                DetectedGameSegment(
                    segment_index=idx + 1,
                    orientation=orient,
                    game_start_sec=game_start_sec,
                    first_move_sec=first_move_sec,
                    game_end_sec=game_end_sec,
                    analysis_start_sec=analysis_start_sec,
                    analysis_end_sec=analysis_end_sec,
                    is_aborted=is_aborted,
                    max_departures_from_init=max_dep,
                    observations=obs_samples,
                    grid_clipped_edges=list(cur_grid.clipped_edges) if cur_grid else [],
                )
            )

        return segments, coarse_obs
    finally:
        cap.release()
