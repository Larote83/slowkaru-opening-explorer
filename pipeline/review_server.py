"""Local assisted manual review server (FastAPI + lightweight HTML/JS).

Run locally:
    uvicorn pipeline.review_server:app --reload --port 8765
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

DB_PATH = Path("data/slowkaru.db")

app = FastAPI(title="Slowkaru Assisted Review Server", version="1.0.0")


def get_db_path() -> Path:
    return DB_PATH


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


class AppearanceUpdate(BaseModel):
    game_uid: str | None = None
    appearance_type: str = Field(
        default="played",
        pattern=r"^(played|reviewed_own|third_party_example|hypothetical|aborted)$",
    )
    introduction_start_sec: int | None = Field(default=None, ge=0)
    game_start_sec: int | None = Field(default=None, ge=0)
    first_move_sec: int | None = Field(default=None, ge=0)
    game_end_sec: int | None = Field(default=None, ge=0)
    analysis_start_sec: int | None = Field(default=None, ge=0)
    analysis_end_sec: int | None = Field(default=None, ge=0)
    match_status: str = Field(
        default="pending_review",
        pattern=r"^(verified|high_confidence_unverified_ts|probable|pending_review|not_found|conflict)$",
    )
    timestamp_status: str = Field(
        default="unverified",
        pattern=r"^(verified_exact|estimated_cv|estimated_asr|unverified)$",
    )
    notes: str | None = None
    reviewer_note: str | None = None


class NewAppearanceCreate(BaseModel):
    appearance_order: int = Field(ge=1)
    appearance_type: str = Field(
        default="played",
        pattern=r"^(played|reviewed_own|third_party_example|hypothetical|aborted)$",
    )
    game_start_sec: int | None = Field(default=None, ge=0)
    observed_color: str | None = Field(default="unknown", pattern=r"^(white|black|unknown)$")
    notes: str | None = None


@app.get("/api/episodes")
def list_episodes() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT e.video_id, e.episode_number, e.episode_label, e.title, e.published_at,
                   e.duration_sec, e.processing_status, e.verification_status,
                   COUNT(va.appearance_id) AS appearances_count,
                   SUM(CASE WHEN va.match_status = 'verified' AND va.timestamp_status = 'verified_exact' THEN 1 ELSE 0 END) AS verified_count
            FROM episodes e
            LEFT JOIN video_appearances va ON va.video_id = e.video_id
            GROUP BY e.video_id
            ORDER BY COALESCE(e.episode_number, 9999), e.published_at, e.video_id
            """
        ).fetchall()
    return [dict(r) for r in rows]


@app.get("/api/appearances")
def list_appearances(
    status: str | None = Query(default=None, description="Filter by match_status or 'pending_all'"),
    video_id: str | None = Query(default=None),
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if status == "pending_all":
        clauses.append("(va.match_status != 'verified' OR va.timestamp_status != 'verified_exact')")
    elif status:
        clauses.append("va.match_status = ?")
        params.append(status)
    if video_id:
        clauses.append("va.video_id = ?")
        params.append(video_id)

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"""
        SELECT va.*, e.episode_number, e.episode_label, e.title AS episode_title,
               e.published_at AS episode_published_at, e.duration_sec AS episode_duration_sec,
               g.source_url AS game_source_url, g.played_at AS game_played_at,
               g.hikaru_color, g.hikaru_elo, g.opponent_username, g.opponent_elo,
               g.result, g.moves_san, g.moves_uci, g.ply_count,
               o.eco, o.full_name_en, o.full_name_es
        FROM video_appearances va
        JOIN episodes e ON e.video_id = va.video_id
        LEFT JOIN games g ON g.game_uid = va.game_uid
        LEFT JOIN openings o ON o.epd = g.opening_epd
        {where}
        ORDER BY COALESCE(e.episode_number, 9999), va.appearance_order
    """
    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()
        results: list[dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            ev_rows = conn.execute(
                """
                SELECT evidence_id, evidence_type, detail, artifact_ref, created_at
                FROM verification_evidence
                WHERE appearance_id = ?
                ORDER BY evidence_id DESC
                """,
                (item["appearance_id"],),
            ).fetchall()
            item["evidences"] = [dict(e) for e in ev_rows]
            results.append(item)
    return results


@app.get("/api/games/candidates")
def search_candidate_games(
    color: str | None = Query(default=None),
    before_date: str | None = Query(default=None),
    q: str | None = Query(default=None),
    min_elo: int | None = Query(default=None),
    max_elo: int | None = Query(default=None),
    limit: int = Query(default=30, ge=1, le=200),
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if color in ("white", "black"):
        clauses.append("g.hikaru_color = ?")
        params.append(color)
    if before_date:
        clauses.append("substr(g.played_at, 1, 10) <= ?")
        params.append(before_date[:10])
    if min_elo is not None:
        clauses.append("g.opponent_elo >= ?")
        params.append(min_elo)
    if max_elo is not None:
        clauses.append("g.opponent_elo <= ?")
        params.append(max_elo)
    if q:
        like = f"%{q.strip()}%"
        clauses.append(
            "(g.moves_san LIKE ? OR g.opponent_username LIKE ? OR COALESCE(o.full_name_en, '') LIKE ? OR COALESCE(o.full_name_es, '') LIKE ? OR COALESCE(o.eco, '') LIKE ?)"
        )
        params.extend([like, like, like, like, like])

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"""
        SELECT g.game_uid, g.source_url, g.played_at, g.time_control,
               g.hikaru_color, g.hikaru_elo, g.opponent_username, g.opponent_elo,
               g.result, g.hikaru_outcome, g.moves_san, g.moves_uci, g.ply_count,
               o.eco, o.full_name_en, o.full_name_es
        FROM games g
        LEFT JOIN openings o ON o.epd = g.opening_epd
        {where}
        ORDER BY g.played_at ASC
        LIMIT ?
    """
    params.append(limit)
    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


@app.post("/api/episodes/{video_id}/appearances")
def create_appearance(video_id: str, payload: NewAppearanceCreate) -> dict[str, Any]:
    with get_conn() as conn:
        ep = conn.execute("SELECT video_id FROM episodes WHERE video_id = ?", (video_id,)).fetchone()
        if not ep:
            raise HTTPException(status_code=404, detail=f"Episode {video_id} not found")
        try:
            cur = conn.execute(
                """
                INSERT INTO video_appearances (
                    video_id, appearance_order, appearance_type, game_start_sec,
                    match_status, timestamp_status, observed_color, notes
                ) VALUES (?, ?, ?, ?, 'pending_review', 'unverified', ?, ?)
                """,
                (
                    video_id,
                    payload.appearance_order,
                    payload.appearance_type,
                    payload.game_start_sec,
                    payload.observed_color,
                    payload.notes,
                ),
            )
            conn.commit()
            return {"appearance_id": cur.lastrowid, "status": "created"}
        except sqlite3.IntegrityError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/appearances/{appearance_id}/review")
def save_appearance_review(appearance_id: int, payload: AppearanceUpdate) -> dict[str, Any]:
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT appearance_id, video_id FROM video_appearances WHERE appearance_id = ?",
            (appearance_id,),
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail=f"Appearance {appearance_id} not found")

        if payload.game_uid:
            g = conn.execute("SELECT game_uid FROM games WHERE game_uid = ?", (payload.game_uid,)).fetchone()
            if not g:
                raise HTTPException(status_code=400, detail=f"Unknown game_uid: {payload.game_uid}")

        conn.execute(
            """
            UPDATE video_appearances
            SET game_uid = ?,
                appearance_type = ?,
                introduction_start_sec = ?,
                game_start_sec = ?,
                first_move_sec = ?,
                game_end_sec = ?,
                analysis_start_sec = ?,
                analysis_end_sec = ?,
                match_status = ?,
                timestamp_status = ?,
                notes = ?,
                updated_at = datetime('now')
            WHERE appearance_id = ?
            """,
            (
                payload.game_uid,
                payload.appearance_type,
                payload.introduction_start_sec,
                payload.game_start_sec,
                payload.first_move_sec,
                payload.game_end_sec,
                payload.analysis_start_sec,
                payload.analysis_end_sec,
                payload.match_status,
                payload.timestamp_status,
                payload.notes,
                appearance_id,
            ),
        )

        ev_detail = json.dumps(
            {
                "game_uid": payload.game_uid,
                "appearance_type": payload.appearance_type,
                "game_start_sec": payload.game_start_sec,
                "first_move_sec": payload.first_move_sec,
                "match_status": payload.match_status,
                "timestamp_status": payload.timestamp_status,
                "reviewer_note": payload.reviewer_note or "",
            },
            ensure_ascii=False,
        )
        conn.execute(
            """
            INSERT INTO verification_evidence (appearance_id, evidence_type, detail)
            VALUES (?, 'manual_human_check', ?)
            """,
            (appearance_id, ev_detail),
        )
        conn.commit()

    return {"appearance_id": appearance_id, "status": "saved", "match_status": payload.match_status, "timestamp_status": payload.timestamp_status}


REVIEW_HTML = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Slowkaru — Revisión Manual Asistida</title>
<style>
  :root { --bg: #0f172a; --card: #1e293b; --muted: #94a3b8; --text: #f1f5f9; --accent: #38bdf8; --ok: #22c55e; --warn: #f59e0b; --err: #ef4444; }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: system-ui, -apple-system, sans-serif; background: var(--bg); color: var(--text); }
  header { padding: 12px 20px; background: #020617; border-bottom: 1px solid #334155; display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
  header h1 { margin: 0; font-size: 16px; color: var(--accent); }
  select, input, button, textarea { background: #0f172a; color: var(--text); border: 1px solid #475569; border-radius: 6px; padding: 6px 10px; font-size: 13px; }
  button { cursor: pointer; font-weight: 600; }
  button:hover { border-color: var(--accent); }
  .btn-ok { background: #14532d; border-color: var(--ok); }
  .btn-warn { background: #78350f; border-color: var(--warn); }
  .btn-err { background: #7f1d1d; border-color: var(--err); }
  .btn-accent { background: #0c4a6e; border-color: var(--accent); }
  main { display: grid; grid-template-columns: 300px 1fr 420px; gap: 14px; padding: 14px; height: calc(100vh - 58px); }
  .panel { background: var(--card); border: 1px solid #334155; border-radius: 10px; padding: 12px; overflow-y: auto; }
  .app-item { padding: 8px 10px; border: 1px solid #334155; border-radius: 8px; margin-bottom: 8px; cursor: pointer; font-size: 12px; }
  .review-muted { color: var(--muted); }
  .review-detail { margin-top: 4px; }
  .review-opening { color: var(--accent); }
  .review-moves { font-family: monospace; }
  .app-item.active { border-color: var(--accent); background: #0c4a6e33; }
  .badge { display: inline-block; padding: 2px 6px; border-radius: 4px; font-size: 11px; margin-right: 4px; background: #334155; }
  .badge.verified { background: #14532d; color: #86efac; }
  .badge.probable { background: #78350f; color: #fde68a; }
  .badge.conflict, .badge.not_found { background: #7f1d1d; color: #fecaca; }
  iframe { width: 100%; aspect-ratio: 16/9; border: 0; border-radius: 8px; background: #000; }
  .grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 8px; }
  .ts-row { display: flex; gap: 4px; align-items: center; margin-top: 4px; }
  .ts-row input { width: 80px; }
  .board { display: grid; grid-template-columns: repeat(8, 34px); grid-template-rows: repeat(8, 34px); border: 2px solid #475569; width: 276px; margin: 8px auto; user-select: none; }
  .sq { width: 34px; height: 34px; display: flex; align-items: center; justify-content: center; font-size: 23px; }
  .sq.light { background: #eeeed2; color: #111; }
  .sq.dark { background: #769656; color: #111; }
  .cand { border: 1px solid #334155; border-radius: 6px; padding: 6px 8px; margin-top: 6px; font-size: 12px; cursor: pointer; }
  .cand.selected { border-color: var(--ok); background: #14532d44; }
  .ev { font-size: 11px; color: var(--muted); border-left: 2px solid var(--accent); padding-left: 6px; margin: 4px 0; word-break: break-word; }
  .status-msg { font-size: 12px; margin-left: auto; color: #86efac; }
  @media (max-width: 1100px) { main { grid-template-columns: 1fr; height: auto; } }
</style>
</head>
<body>
<header>
  <h1>Slowkaru — Revisión Manual Asistida</h1>
  <select id="filterStatus">
    <option value="pending_all">Pendientes / No verificadas</option>
    <option value="">Todas</option>
    <option value="probable">Probables</option>
    <option value="pending_review">Pending review</option>
    <option value="high_confidence_unverified_ts">Alta confianza (TS pendiente)</option>
    <option value="conflict">Conflicto</option>
    <option value="not_found">No localizada</option>
    <option value="verified">Verificadas</option>
  </select>
  <select id="filterEpisode"><option value="">Todos los episodios</option></select>
  <button onclick="loadAppearances()">Recargar</button>
  <span id="statusMsg" class="status-msg"></span>
</header>

<main>
  <section class="panel" id="listPanel">Cargando apariciones...</section>

  <section class="panel" id="videoPanel">
    <div id="epMeta" style="font-size:13px;margin-bottom:8px;color:var(--muted);">Selecciona una aparición.</div>
    <iframe id="ytPlayer" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>

    <div style="margin-top:10px;display:flex;gap:6px;align-items:center;flex-wrap:wrap;">
      <label style="font-size:12px;">Ajustar campo activo:</label>
      <select id="activeTsField">
        <option value="game_start_sec">game_start_sec</option>
        <option value="introduction_start_sec">introduction_start_sec</option>
        <option value="first_move_sec">first_move_sec</option>
        <option value="game_end_sec">game_end_sec</option>
        <option value="analysis_start_sec">analysis_start_sec</option>
        <option value="analysis_end_sec">analysis_end_sec</option>
      </select>
      <button onclick="nudgeTs(-5)">-5s</button>
      <button onclick="nudgeTs(-1)">-1s</button>
      <button onclick="nudgeTs(1)">+1s</button>
      <button onclick="nudgeTs(5)">+5s</button>
      <button class="btn-accent" onclick="seekPlayer()">Ir en YouTube</button>
      <a id="ytExtLink" href="#" target="_blank" style="color:var(--accent);font-size:12px;margin-left:auto;">Abrir en YouTube ↗</a>
    </div>

    <div class="grid2">
      <div><label style="font-size:11px;">introduction_start_sec</label><div class="ts-row"><input type="number" id="introduction_start_sec" min="0" /><span id="fmt_introduction_start_sec" style="font-size:11px;color:var(--muted);"></span></div></div>
      <div><label style="font-size:11px;">game_start_sec ★</label><div class="ts-row"><input type="number" id="game_start_sec" min="0" /><span id="fmt_game_start_sec" style="font-size:11px;color:var(--muted);"></span></div></div>
      <div><label style="font-size:11px;">first_move_sec</label><div class="ts-row"><input type="number" id="first_move_sec" min="0" /><span id="fmt_first_move_sec" style="font-size:11px;color:var(--muted);"></span></div></div>
      <div><label style="font-size:11px;">game_end_sec</label><div class="ts-row"><input type="number" id="game_end_sec" min="0" /><span id="fmt_game_end_sec" style="font-size:11px;color:var(--muted);"></span></div></div>
      <div><label style="font-size:11px;">analysis_start_sec</label><div class="ts-row"><input type="number" id="analysis_start_sec" min="0" /><span id="fmt_analysis_start_sec" style="font-size:11px;color:var(--muted);"></span></div></div>
      <div><label style="font-size:11px;">analysis_end_sec</label><div class="ts-row"><input type="number" id="analysis_end_sec" min="0" /><span id="fmt_analysis_end_sec" style="font-size:11px;color:var(--muted);"></span></div></div>
    </div>

    <div class="grid2" style="margin-top:10px;">
      <div>
        <label style="font-size:11px;">appearance_type</label><br/>
        <select id="appearance_type" style="width:100%;">
          <option value="played">played (jugada en episodio)</option>
          <option value="reviewed_own">reviewed_own</option>
          <option value="third_party_example">third_party_example (tercero)</option>
          <option value="hypothetical">hypothetical</option>
          <option value="aborted">aborted (abortada)</option>
        </select>
      </div>
      <div>
        <label style="font-size:11px;">game_uid asignado</label><br/>
        <input id="game_uid" style="width:100%;" placeholder="chesscom:..." />
      </div>
    </div>

    <div style="margin-top:8px;">
      <label style="font-size:11px;">Notas</label>
      <textarea id="notes" rows="2" style="width:100%;"></textarea>
    </div>

    <div style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap;">
      <button class="btn-ok" onclick="submitReview('verified', 'verified_exact')">✓ Confirmar (verified + verified_exact)</button>
      <button class="btn-accent" onclick="submitReview('high_confidence_unverified_ts', 'estimated_cv')">Guardar (TS pendiente)</button>
      <button class="btn-warn" onclick="submitReview('conflict', 'unverified')">⚠ Marcar conflicto</button>
      <button class="btn-err" onclick="submitReview('not_found', 'unverified')">✗ No localizada</button>
    </div>

    <div style="margin-top:12px;">
      <strong style="font-size:12px;">Evidencias registradas</strong>
      <div id="evidencesBox"></div>
    </div>
  </section>

  <section class="panel">
    <strong style="font-size:13px;">Tablero sincronizado & Candidatas Chess.com</strong>
    <div class="board" id="chessBoard"></div>
    <div style="display:flex;justify-content:center;gap:6px;margin-bottom:8px;">
      <button onclick="setPly(0)">|&lt;</button>
      <button onclick="setPly(curPly - 1)">&lt;</button>
      <span id="plyLabel" style="font-size:12px;align-self:center;">Ply 0</span>
      <button onclick="setPly(curPly + 1)">&gt;</button>
      <button onclick="setPly(curMoves.length)">&gt;|</button>
      <button onclick="flipBoard = !flipBoard; renderBoard();">Flip</button>
    </div>
    <div id="movesBox" style="font-size:11px;color:var(--muted);max-height:68px;overflow:auto;margin-bottom:8px;font-family:monospace;"></div>

    <div style="display:flex;gap:6px;margin-bottom:6px;">
      <input id="candQuery" placeholder="Buscar apertura / SAN / rival..." style="flex:1;" />
      <select id="candColor"><option value="">Color</option><option value="white">Blancas</option><option value="black">Negras</option></select>
      <button onclick="loadCandidates()">Buscar</button>
    </div>
    <div id="candidatesList"></div>
  </section>
</main>

<script>
const PIECE_UNI = { P:'♙', N:'♘', B:'♗', R:'♖', Q:'♕', K:'♔', p:'♟', n:'♞', b:'♝', r:'♜', q:'♛', k:'♚' };
let appearances = [];
let currentApp = null;
let curMoves = [];
let curSan = [];
let curPly = 0;
let flipBoard = false;

function fmtSec(v) {
  if (v === null || v === undefined || v === '') return '';
  const n = parseInt(v, 10);
  if (isNaN(n)) return '';
  const m = Math.floor(n / 60), s = n % 60;
  return `${String(m).padStart(2,'0')}:${String(s).padStart(2,'0')}`;
}

function updateFmtLabels() {
  for (const k of ['introduction_start_sec','game_start_sec','first_move_sec','game_end_sec','analysis_start_sec','analysis_end_sec']) {
    document.getElementById('fmt_' + k).textContent = fmtSec(document.getElementById(k).value);
  }
}

async function init() {
  const eps = await (await fetch('/api/episodes')).json();
  const sel = document.getElementById('filterEpisode');
  for (const e of eps) {
    const opt = document.createElement('option');
    opt.value = e.video_id;
    opt.textContent = `${e.episode_label || '?'} — ${e.title.slice(0,42)} (${e.verified_count||0}/${e.appearances_count||0})`;
    sel.appendChild(opt);
  }
  await loadAppearances();
}

function textElement(tag, value, className = '') {
  const element = document.createElement(tag);
  element.textContent = value;
  element.className = className;
  return element;
}

async function loadAppearances() {
  const st = document.getElementById('filterStatus').value;
  const vid = document.getElementById('filterEpisode').value;
  const params = new URLSearchParams();
  if (st) params.set('status', st);
  if (vid) params.set('video_id', vid);
  appearances = await (await fetch('/api/appearances?' + params)).json();
  const box = document.getElementById('listPanel');
  box.replaceChildren();
  if (!appearances.length) {
    box.append(textElement('div', 'No hay apariciones con este filtro.', 'review-muted'));
    return;
  }
  appearances.forEach((a, idx) => {
    const div = document.createElement('div');
    div.className = 'app-item' + (currentApp && currentApp.appearance_id === a.appearance_id ? ' active' : '');
    const header = document.createElement('div');
    header.append(
      textElement('strong', `${a.episode_label || a.video_id} · #${a.appearance_order}`),
      ` (${fmtSec(a.game_start_sec) || '--:--'})`,
    );
    const badges = document.createElement('div');
    badges.className = 'review-detail';
    badges.append(
      textElement('span', a.match_status, 'badge ' + a.match_status),
      textElement('span', a.timestamp_status, 'badge'),
      textElement('span', a.appearance_type, 'badge'),
    );
    div.append(
      header, badges,
      textElement('div', a.full_name_es || a.full_name_en || a.observed_opening_hint || 'Sin apertura', 'review-muted review-detail'),
    );
    div.onclick = () => selectAppearance(idx);
    box.appendChild(div);
  });
  if (!currentApp || !appearances.some(a => a.appearance_id === currentApp.appearance_id)) {
    selectAppearance(0);
  }
}

function selectAppearance(idx) {
  currentApp = appearances[idx];
  document.querySelectorAll('.app-item').forEach((el, i) => el.classList.toggle('active', i === idx));
  document.getElementById('epMeta').replaceChildren(
    textElement('strong', `${currentApp.episode_label || ''} ${currentApp.episode_title}`),
    ` · ${currentApp.episode_published_at || ''} · Color obs: `,
    textElement('b', currentApp.observed_color || '?'),
  );
  for (const k of ['introduction_start_sec','game_start_sec','first_move_sec','game_end_sec','analysis_start_sec','analysis_end_sec']) {
    document.getElementById(k).value = currentApp[k] ?? '';
  }
  document.getElementById('appearance_type').value = currentApp.appearance_type || 'played';
  document.getElementById('game_uid').value = currentApp.game_uid || '';
  document.getElementById('notes').value = currentApp.notes || '';
  updateFmtLabels();
  seekPlayer();

  const evBox = document.getElementById('evidencesBox');
  const evidences = currentApp.evidences || [];
  evBox.replaceChildren();
  if (evidences.length === 0) evBox.append(textElement('div', 'Sin evidencias registradas.', 'ev'));
  for (const evidence of evidences) {
    const row = textElement('div', '', 'ev');
    row.append(textElement('b', evidence.evidence_type), `: ${evidence.detail}`);
    evBox.append(row);
  }

  flipBoard = (currentApp.hikaru_color || currentApp.observed_color) === 'black';
  loadMoves(currentApp.moves_uci || '', currentApp.moves_san || '');
  document.getElementById('candColor').value = currentApp.observed_color === 'white' || currentApp.observed_color === 'black' ? currentApp.observed_color : '';
  loadCandidates();
}

function seekPlayer() {
  if (!currentApp) return;
  const field = document.getElementById('activeTsField').value;
  const sec = parseInt(document.getElementById(field).value || document.getElementById('game_start_sec').value || '0', 10) || 0;
  document.getElementById('ytPlayer').src = `https://www.youtube.com/embed/${currentApp.video_id}?start=${sec}&autoplay=0`;
  document.getElementById('ytExtLink').href = `https://www.youtube.com/watch?v=${currentApp.video_id}&t=${sec}s`;
  updateFmtLabels();
}

function nudgeTs(delta) {
  const field = document.getElementById('activeTsField').value;
  const el = document.getElementById(field);
  const cur = parseInt(el.value || '0', 10) || 0;
  el.value = Math.max(0, cur + delta);
  seekPlayer();
}

function loadMoves(uciStr, sanStr) {
  curMoves = uciStr ? uciStr.trim().split(/\\s+/) : [];
  curSan = sanStr ? sanStr.trim().split(/\\s+/) : [];
  curPly = Math.min(10, curMoves.length);
  document.getElementById('movesBox').textContent = curSan.map((m, i) => (i % 2 === 0 ? `${Math.floor(i/2)+1}.${m}` : m)).join(' ');
  renderBoard();
}

function setPly(p) {
  curPly = Math.max(0, Math.min(curMoves.length, p));
  renderBoard();
}

function buildBoardAtPly(ply) {
  const b = [
    ['r','n','b','q','k','b','n','r'],
    ['p','p','p','p','p','p','p','p'],
    ['','','','','','','',''],
    ['','','','','','','',''],
    ['','','','','','','',''],
    ['','','','','','','',''],
    ['P','P','P','P','P','P','P','P'],
    ['R','N','B','Q','K','B','N','R'],
  ];
  for (let i = 0; i < ply && i < curMoves.length; i++) {
    const u = curMoves[i];
    if (u.length < 4) continue;
    const fc = u.charCodeAt(0) - 97, fr = 8 - parseInt(u[1], 10);
    const tc = u.charCodeAt(2) - 97, tr = 8 - parseInt(u[3], 10);
    let piece = b[fr][fc];
    b[fr][fc] = '';
    // Handle castling rook move
    if ((piece === 'K' || piece === 'k') && Math.abs(tc - fc) === 2) {
      if (tc === 6) { b[tr][5] = b[tr][7]; b[tr][7] = ''; }
      if (tc === 2) { b[tr][3] = b[tr][0]; b[tr][0] = ''; }
    }
    // Handle en passant capture
    if ((piece === 'P' || piece === 'p') && fc !== tc && b[tr][tc] === '') {
      b[fr][tc] = '';
    }
    if (u.length === 5) {
      piece = piece === piece.toUpperCase() ? u[4].toUpperCase() : u[4].toLowerCase();
    }
    b[tr][tc] = piece;
  }
  return b;
}

function renderBoard() {
  const b = buildBoardAtPly(curPly);
  const el = document.getElementById('chessBoard');
  el.replaceChildren();
  for (let rr = 0; rr < 8; rr++) {
    for (let cc = 0; cc < 8; cc++) {
      const r = flipBoard ? 7 - rr : rr;
      const c = flipBoard ? 7 - cc : cc;
      const sq = document.createElement('div');
      sq.className = 'sq ' + ((r + c) % 2 === 0 ? 'light' : 'dark');
      const p = b[r][c];
      sq.textContent = p ? PIECE_UNI[p] : '';
      el.appendChild(sq);
    }
  }
  document.getElementById('plyLabel').textContent = `Ply ${curPly}/${curMoves.length}`;
}

async function loadCandidates() {
  const params = new URLSearchParams();
  const color = document.getElementById('candColor').value;
  const q = document.getElementById('candQuery').value;
  if (color) params.set('color', color);
  if (q) params.set('q', q);
  if (currentApp && currentApp.episode_published_at) params.set('before_date', currentApp.episode_published_at);
  params.set('limit', '25');
  const cands = await (await fetch('/api/games/candidates?' + params)).json();
  const box = document.getElementById('candidatesList');
  box.replaceChildren();
  const selectedUid = document.getElementById('game_uid').value;
  for (const g of cands) {
    const div = document.createElement('div');
    div.className = 'cand' + (g.game_uid === selectedUid ? ' selected' : '');
    const header = document.createElement('div');
    header.append(
      textElement('b', g.played_at?.slice(0, 10) || ''),
      ` · Hikaru (${g.hikaru_color}, ${g.hikaru_elo}) vs ${g.opponent_username} (${g.opponent_elo}) · `,
      textElement('b', g.result),
    );
    div.append(
      header,
      textElement('div', `${g.eco || ''} ${g.full_name_es || g.full_name_en || ''}`, 'review-opening'),
      textElement('div', (g.moves_san || '').split(' ').slice(0, 12).join(' '), 'review-muted review-moves'),
    );
    div.onclick = () => {
      document.getElementById('game_uid').value = g.game_uid;
      flipBoard = g.hikaru_color === 'black';
      loadMoves(g.moves_uci, g.moves_san);
      document.querySelectorAll('.cand').forEach(c => c.classList.remove('selected'));
      div.classList.add('selected');
    };
    box.appendChild(div);
  }
}

function intOrNull(id) {
  const v = document.getElementById(id).value;
  return v === '' ? null : parseInt(v, 10);
}

async function submitReview(matchStatus, tsStatus) {
  if (!currentApp) return;
  const body = {
    game_uid: document.getElementById('game_uid').value.trim() || null,
    appearance_type: document.getElementById('appearance_type').value,
    introduction_start_sec: intOrNull('introduction_start_sec'),
    game_start_sec: intOrNull('game_start_sec'),
    first_move_sec: intOrNull('first_move_sec'),
    game_end_sec: intOrNull('game_end_sec'),
    analysis_start_sec: intOrNull('analysis_start_sec'),
    analysis_end_sec: intOrNull('analysis_end_sec'),
    match_status: matchStatus,
    timestamp_status: tsStatus,
    notes: document.getElementById('notes').value.trim() || null,
    reviewer_note: `UI action: ${matchStatus}/${tsStatus}`,
  };
  const res = await fetch(`/api/appearances/${currentApp.appearance_id}/review`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  const msg = document.getElementById('statusMsg');
  if (res.ok) {
    msg.textContent = `Guardado #${currentApp.appearance_id}: ${matchStatus} / ${tsStatus}`;
    await loadAppearances();
  } else {
    msg.textContent = 'Error al guardar: ' + await res.text();
  }
}

init();
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse(REVIEW_HTML)
