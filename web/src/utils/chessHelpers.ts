import { Chess } from 'chess.js';
import type { Appearance, AppearanceType, EpdIndexEntry, MatchStatus, TimestampStatus } from '../types';

/**
 * Produce canonical 4-field EPD identical to python-chess `board.epd()`:
 * field 4 (en passant) is kept ONLY if a legal en passant capture exists, otherwise '-'.
 */
export function canonicalEpd(chess: Chess): string {
  return chess.fen().split(' ', 4).join(' ');
}

// Matches the default export depth in pipeline/04_export_and_audit.py.
const INDEX_MAX_PLY = 40;

export function filteredContinuations(epd: string, entry: EpdIndexEntry, appearances: Appearance[]) {
  const validMoves = new Map(Object.entries(entry.m).map(([san, move]) => [move.u, san]));
  const counts = new Map<string, number>();
  for (const app of appearances) {
    if (!app.moves_uci) continue;
    const board = new Chess();
    const seen = new Set<string>();
    for (const uci of app.moves_uci.split(/\s+/).slice(0, INDEX_MAX_PLY)) {
      const san = validMoves.get(uci);
      if (san && !seen.has(san) && canonicalEpd(board) === epd) {
        counts.set(san, (counts.get(san) ?? 0) + 1);
        seen.add(san);
      }
      board.move({ from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci[4] });
    }
  }
  return [...counts].map(([san, n]) => ({ san, n }));
}

export function formatTime(sec: number | null | undefined): string {
  if (sec === null || sec === undefined || Number.isNaN(sec)) return '--:--';
  const total = Math.max(0, Math.floor(sec));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  if (h > 0) {
    return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
  }
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

export function formatDuration(sec: number | null | undefined): string {
  if (sec === null || sec === undefined || sec <= 0) return '—';
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  if (m === 0) return `${s}s`;
  return `${m}m ${String(s).padStart(2, '0')}s`;
}

export const MATCH_STATUS_META: Record<MatchStatus, { label: string; tone: string }> = {
  verified: { label: 'Verificada', tone: 'badge-ok' },
  high_confidence_unverified_ts: { label: 'Alta confianza (marca pendiente)', tone: 'badge-info' },
  probable: { label: 'Probable', tone: 'badge-warn' },
  pending_review: { label: 'Pendiente de revisión', tone: 'badge-warn' },
  not_found: { label: 'No localizada en Chess.com', tone: 'badge-err' },
  conflict: { label: 'Conflicto entre fuentes', tone: 'badge-err' },
};

export const TS_STATUS_META: Record<TimestampStatus, { label: string; tone: string }> = {
  verified_exact: { label: 'Marca exacta (±1s)', tone: 'badge-ok' },
  estimated_cv: { label: 'Marca estimada CV', tone: 'badge-info' },
  estimated_asr: { label: 'Marca estimada ASR', tone: 'badge-warn' },
  unverified: { label: 'Sin verificar', tone: 'badge-muted' },
};

export const APPEARANCE_TYPE_LABEL: Record<AppearanceType, string> = {
  played: 'Jugada por Hikaru',
  reviewed_own: 'Partida propia revisada',
  third_party_example: 'Ejemplo de tercero',
  hypothetical: 'Variante hipotética',
  aborted: 'Partida abortada',
};

export function openingRoleLabel(role: Appearance['opening_role'], color: Appearance['hikaru_color']): string {
  if (role === 'hikaru_plays') {
    return color === 'white' ? 'Hikaru juega con blancas' : 'Hikaru juega con negras';
  }
  if (role === 'hikaru_faces') {
    return color === 'white' ? 'Hikaru se enfrenta con blancas' : 'Hikaru se enfrenta con negras';
  }
  if (role === 'mutual') return 'Estructura mutua';
  return 'Sin rol definido';
}

export function outcomeLabel(outcome: Appearance['hikaru_outcome']): string {
  if (outcome === 'win') return 'Victoria';
  if (outcome === 'loss') return 'Derrota';
  if (outcome === 'draw') return 'Tablas';
  return '—';
}

function triggerDownload(filename: string, content: string, mime: string): void {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

function csvEscape(val: unknown): string {
  const s = val === null || val === undefined ? '' : String(val);
  if (/[",\n\r]/.test(s)) {
    return `"${s.replace(/"/g, '""')}"`;
  }
  return s;
}

export function exportAppearancesCsv(items: Appearance[], filename = 'slowkaru_filtrado.csv'): void {
  const cols: (keyof Appearance)[] = [
    'appearance_id',
    'episode_label',
    'video_id',
    'appearance_order',
    'appearance_type',
    'game_start_sec',
    'analysis_start_sec',
    'youtube_game_url',
    'chesscom_url',
    'hikaru_color',
    'hikaru_elo',
    'opponent_username',
    'opponent_elo',
    'result',
    'eco',
    'full_name_es',
    'full_name_en',
    'opening_role',
    'match_status',
    'timestamp_status',
    'moves_san',
  ];
  const header = cols.join(',');
  const lines = items.map((item) => cols.map((c) => csvEscape(item[c])).join(','));
  triggerDownload(filename, '\uFEFF' + [header, ...lines].join('\n'), 'text/csv;charset=utf-8;');
}

export function exportAppearancesJson(items: Appearance[], filename = 'slowkaru_filtrado.json'): void {
  triggerDownload(filename, JSON.stringify(items, null, 2), 'application/json;charset=utf-8;');
}

export function buildSinglePgn(a: Appearance): string {
  const white = a.hikaru_color === 'white' ? 'ch355isgrt (GMHikaru)' : (a.opponent_username || '?');
  const black = a.hikaru_color === 'black' ? 'ch355isgrt (GMHikaru)' : (a.opponent_username || '?');
  const whiteElo = a.hikaru_color === 'white' ? a.hikaru_elo : a.opponent_elo;
  const blackElo = a.hikaru_color === 'black' ? a.hikaru_elo : a.opponent_elo;
  const headers: string[] = [
    `[Event "Master Slowkaru ${a.episode_label}"]`,
    `[Site "${a.chesscom_url || 'Chess.com'}"]`,
    `[Date "${a.played_at ? a.played_at.slice(0, 10).replace(/-/g, '.') : '????.??.??'}"]`,
    `[White "${white}"]`,
    `[Black "${black}"]`,
    `[Result "${a.result || '*'}"]`,
    `[WhiteElo "${whiteElo ?? '?'}"]`,
    `[BlackElo "${blackElo ?? '?'}"]`,
    `[ECO "${a.eco || '?'}"]`,
    `[OpeningES "${a.full_name_es || ''}"]`,
    `[OpeningEN "${a.full_name_en || ''}"]`,
    `[SlowkaruEpisode "${a.episode_label}"]`,
    `[YouTubeVideo "${a.youtube_game_url || ''}"]`,
  ];
  if (a.youtube_analysis_url) {
    headers.push(`[YouTubeAnalysis "${a.youtube_analysis_url}"]`);
  }
  headers.push(`[VerificationStatus "${a.match_status} / ${a.timestamp_status}"]`);

  const sanTokens = (a.moves_san || '').trim().split(/\s+/).filter(Boolean);
  const moveStr = sanTokens
    .map((m, i) => (i % 2 === 0 ? `${Math.floor(i / 2) + 1}. ${m}` : m))
    .join(' ');
  return `${headers.join('\n')}\n\n${moveStr} ${a.result || '*'}`.trim();
}

export function exportAppearancesPgn(items: Appearance[], filename = 'slowkaru_filtrado.pgn'): void {
  const valid = items.filter((a) => a.moves_san);
  const body = valid.map(buildSinglePgn).join('\n\n') + '\n';
  triggerDownload(filename, body, 'application/x-chess-pgn;charset=utf-8;');
}

/** Update the classification of an existing collection while preserving its historical PGN metadata. */
export function alignCollectionEco(pgn: string, items: Appearance[]): string {
  const openings = new Map(items.map((item) => [`${item.video_id}/${item.appearance_order}`, item.eco]));
  return pgn.replace(/^\[Event [^\r\n]+\]\r?\n(?:\[[^\r\n]*\]\r?\n)*/gm, (headers) => {
    const video = headers.match(/^\[SlowkaruVideoId "([^"]+)"\]/m)?.[1];
    const order = headers.match(/^\[SlowkaruAppearanceOrder "(\d+)"\]/m)?.[1];
    const eco = openings.get(`${video}/${order}`);
    const original = headers.match(/^\[ECO "([^"]+)"\](\r?\n)/m);
    if (!eco || original?.[1] === eco) return headers;
    if (!original) return headers + `[ECO "${eco}"]${headers.includes('\r\n') ? '\r\n' : '\n'}`;
    const [, sourceEco, newline] = original;
    return headers.replace(original[0], `[ECO "${eco}"]${newline}[ECOChessCom "${sourceEco}"]${newline}`);
  });
}

export async function exportCollectionPgn(items: Appearance[]): Promise<void> {
  const response = await fetch('./data/slowkaru_all.pgn');
  if (!response.ok) throw new Error('No se pudo descargar la colección PGN.');
  const pgn = alignCollectionEco(await response.text(), items);
  triggerDownload('slowkaru_all.pgn', pgn, 'application/x-chess-pgn;charset=utf-8;');
}
