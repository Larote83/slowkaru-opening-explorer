import { useId, useState } from 'react';
import { Download, ExternalLink, Eye, Play, Sparkles } from 'lucide-react';
import type { Appearance } from '../types';
import {
  APPEARANCE_TYPE_LABEL,
  MATCH_STATUS_META,
  TS_STATUS_META,
  exportAppearancesPgn,
  formatDuration,
  formatTime,
  OPENING_ROLE_LABELS,
  outcomeLabel,
} from '../utils/chessHelpers';

interface GameCardProps {
  item: Appearance;
  onOpenBoard: (item: Appearance) => void;
}

export function GameCard({ item, onOpenBoard }: GameCardProps) {
  const moreId = useId();
  const [moreOpen, setMoreOpen] = useState(false);
  const matchMeta = MATCH_STATUS_META[item.match_status] || {
    label: item.match_status,
    tone: 'badge-muted',
  };
  const tsMeta = TS_STATUS_META[item.timestamp_status] || {
    label: item.timestamp_status,
    tone: 'badge-muted',
  };
  const isSpecial = item.appearance_type !== 'played';
  const titleEs = item.full_name_es || item.full_name_en || 'Apertura sin identificar';
  const showEnSub = item.full_name_en && item.full_name_en !== titleEs;

  return (
    <article className={`game-card ${isSpecial ? 'game-card-special' : ''} ${moreOpen ? 'game-card-expanded' : ''}`}>
      <div className="card-head">
        <div className="card-title-block">
          <div className="card-tags-top">
            <span className="ep-pill">Ep. {item.episode_label}</span>
            {item.eco && <span className="eco-pill">{item.eco}</span>}
            <span className={`color-pill ${item.hikaru_color === 'white' ? 'pill-white' : 'pill-black'}`}>
              Hikaru: {item.hikaru_color === 'white' ? 'blancas' : item.hikaru_color === 'black' ? 'negras' : 'color sin indicar'}
            </span>
            {isSpecial && (
              <span className="badge badge-warn">{APPEARANCE_TYPE_LABEL[item.appearance_type]}</span>
            )}
          </div>
          <h3 className="card-opening-title">{titleEs}</h3>
          {showEnSub && <div className="card-opening-en">{item.full_name_en}</div>}
        </div>
        <div className="card-time-box">
          <div className="card-ts">{formatTime(item.game_start_sec)}</div>
          <div className="card-dur">Duración: {formatDuration(item.video_duration_sec)}</div>
        </div>
      </div>

      <div className="card-meta-grid">
        <div>
          <span className="meta-k">Rol:</span>{' '}
          <span className="meta-v">{OPENING_ROLE_LABELS[item.opening_role ?? 'neutral']}</span>
        </div>
        <div>
          <span className="meta-k">ELO:</span>{' '}
          <span className="meta-v">
            Hikaru <b>{item.hikaru_elo ?? '—'}</b> vs Rival <b>{item.opponent_elo ?? '—'}</b>
          </span>
        </div>
        <div>
          <span className="meta-k">Resultado:</span>{' '}
          <span className="meta-v">
            <b>{item.result ?? '—'}</b> ({outcomeLabel(item.hikaru_outcome)})
          </span>
        </div>
        <div>
          <span className="meta-k">Publicado:</span>{' '}
          <span className="meta-v">{item.episode_published_at || '—'}</span>
        </div>
      </div>

      <div className="card-badges-row">
        <span className={`badge ${matchMeta.tone}`}>Partida: {matchMeta.label}</span>
        <span className={`badge ${tsMeta.tone}`}>Minuto del vídeo: {tsMeta.label}</span>
        {item.ply_count ? <span className="badge badge-muted">{Math.ceil(item.ply_count / 2)} jugadas</span> : null}
      </div>

      {item.moves_san && (
        <div className="card-moves-preview">
          {item.moves_san
            .split(' ')
            .slice(0, 14)
            .map((m, i) => (i % 2 === 0 ? `${Math.floor(i / 2) + 1}.${m}` : m))
            .join(' ')}
          {item.moves_san.split(' ').length > 14 ? ' …' : ''}
        </div>
      )}

      {isSpecial && item.notes && <div className="card-note">{item.notes}</div>}

      <div className="card-actions">
        {item.youtube_game_url && (
          <a
            href={item.youtube_game_url}
            target="_blank"
            rel="noopener noreferrer"
            className="btn btn-primary"
          >
            <Play size={15} />
            <span className="card-video-full">Ver partida en YouTube ({formatTime(item.game_start_sec)})</span>
            <span className="card-video-short">YouTube ({formatTime(item.game_start_sec)})</span>
          </a>
        )}
        {item.moves_uci && (
          <button type="button" className="btn btn-ghost" onClick={() => onOpenBoard(item)}>
            <Eye size={14} /> Tablero
          </button>
        )}
        <button
          type="button"
          className="btn btn-ghost card-more-trigger"
          aria-label="Más acciones y detalles"
          aria-expanded={moreOpen}
          aria-controls={moreId}
          onClick={() => setMoreOpen((open) => !open)}
        >⋯</button>
      </div>
      <div id={moreId} className="card-secondary-actions">
        {item.youtube_analysis_url && (
          <a
            href={item.youtube_analysis_url}
            target="_blank"
            rel="noopener noreferrer"
            className="btn btn-secondary"
          >
            <Sparkles size={14} /> Ver análisis ({formatTime(item.analysis_start_sec)})
          </a>
        )}
        {item.youtube_intro_url && (
          <a
            href={item.youtube_intro_url}
            target="_blank"
            rel="noopener noreferrer"
            className="btn btn-ghost"
            title="Ir a la introducción educativa antes de la partida"
          >
            Intro ({formatTime(item.introduction_start_sec)})
          </a>
        )}
        {item.chesscom_url && (
          <a
            href={item.chesscom_url}
            target="_blank"
            rel="noopener noreferrer"
            className="btn btn-ghost"
          >
            <ExternalLink size={14} /> Chess.com
          </a>
        )}
        {item.moves_san && (
          <button
            type="button"
            className="btn btn-ghost"
            onClick={() => exportAppearancesPgn([item], `slowkaru_${item.episode_label.replace('#', 'ep')}_g${item.appearance_order}.pgn`)}
          >
            <Download size={14} /> PGN
          </button>
        )}
      </div>
    </article>
  );
}
