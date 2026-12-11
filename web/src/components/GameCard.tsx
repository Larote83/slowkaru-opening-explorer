import { catalogNote } from '../i18n/catalogText';
import { useLanguage } from '../i18n/LanguageProvider';
import { useId, useState } from 'react';
import { Download, ExternalLink, Eye, Play, Sparkles, X } from 'lucide-react';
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
import { VideoLink } from './VideoLink';
import { InlineVideoPlayer, useInlineVideo, type VideoMoment } from './InlineVideoPlayer';
import { youtubeEmbedUrl } from '../utils/youtube';

interface GameCardProps {
  item: Appearance;
  onOpenBoard: (item: Appearance) => void;
}

export function GameCard({ item, onOpenBoard }: GameCardProps) {
  const { t, language, localized } = useLanguage();
  const moreId = useId();
  const [moreOpen, setMoreOpen] = useState(false);
  const playerId = `${moreId}-video`;
  const { online, isOpen, open, toggle } = useInlineVideo(playerId);
  const [selectedMoment, setSelectedMoment] = useState<VideoMoment['label']>('Partida');
  const matchMeta = MATCH_STATUS_META[item.match_status];
  const tsMeta = TS_STATUS_META[item.timestamp_status];
  const outcome = outcomeLabel(item.hikaru_outcome);
  const isSpecial = item.appearance_type !== 'played';
  const title = localized(item.full_name_es, item.full_name_en) || t('Apertura sin identificar');
  const showEnSub = language === 'es' && item.full_name_en && item.full_name_en !== title;
  const moments: VideoMoment[] = [];
  for (const [label, seconds, href] of [
    ['Partida', item.game_start_sec, item.youtube_game_url],
    ['Análisis', item.analysis_start_sec, item.youtube_analysis_url],
  ] as const) {
    if (seconds === null || !href) continue;
    const embedUrl = youtubeEmbedUrl(item.video_id, seconds);
    if (embedUrl) moments.push({ label, seconds, href, embedUrl });
  }
  const activeMoment = moments.find(({ label }) => label === selectedMoment) ?? moments[0];
  const hasAnalysis = moments.some(({ label }) => label === 'Análisis');

  return (
    <article className={`game-card ${isSpecial ? 'game-card-special' : ''} ${moreOpen ? 'game-card-expanded' : ''}`}>
      <div className="card-head">
        <div className="card-title-block">
          <div className="card-tags-top">
            <span className="ep-pill">Ep. {item.episode_label}</span>
            {item.eco && <span className="eco-pill">{item.eco}</span>}
            <span className={`color-pill ${item.hikaru_color === 'white' ? 'pill-white' : 'pill-black'}`}>
              Hikaru: {item.hikaru_color === 'white' ? t('blancas') : item.hikaru_color === 'black' ? t('negras') : t('color sin indicar')}
            </span>
            {item.opponent_elo !== null && (
              <span className="badge badge-muted">{t('Rival:') + ' '}{item.opponent_elo}{' ' + t('ELO')}</span>
            )}
            {isSpecial && (
              <span className="badge badge-warn">{t(APPEARANCE_TYPE_LABEL[item.appearance_type])}</span>
            )}
          </div>
          <h3 className="card-opening-title">{title}</h3>
          {showEnSub && <div className="card-opening-en">{item.full_name_en}</div>}
        </div>
        <div className="card-time-box">
          <div className="card-ts">{formatTime(item.game_start_sec)}</div>
          <div className="card-dur">{t('Duración:') + ' '}{formatDuration(item.video_duration_sec)}</div>
        </div>
      </div>

      <div className="card-meta-grid">
        <div>
          <span className="meta-k">{t('Rol:')}</span>{' '}
          <span className="meta-v">{t(OPENING_ROLE_LABELS[item.opening_role ?? 'neutral'])}</span>
        </div>
        <div>
          <span className="meta-k">{t('ELO de Hikaru:')}</span>{' '}
          <span className="meta-v"><b>{item.hikaru_elo ?? '—'}</b></span>
        </div>
        <div>
          <span className="meta-k">{t('Resultado:')}</span>{' '}
          <span className="meta-v">
            <b>{item.result ?? '—'}</b> ({outcome === '—' ? outcome : t(outcome)})
          </span>
        </div>
        <div>
          <span className="meta-k">{t('Publicado:')}</span>{' '}
          <span className="meta-v">{item.episode_published_at || '—'}</span>
        </div>
      </div>

      <div className="card-badges-row">
        <span className={`badge ${matchMeta?.tone ?? 'badge-muted'}`}>{t('Partida:') + ' '}{matchMeta ? t(matchMeta.label) : item.match_status}</span>
        <span className={`badge ${tsMeta?.tone ?? 'badge-muted'}`}>{t('Minuto del vídeo:') + ' '}{tsMeta ? t(tsMeta.label) : item.timestamp_status}</span>
        {item.ply_count ? <span className="badge badge-muted">{Math.ceil(item.ply_count / 2)}{' ' + t('jugadas')}</span> : null}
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

      {isSpecial && item.notes && <div className="card-note">{catalogNote(item.notes, language, t)}</div>}

      <div className="card-actions">
        {moments.length > 0 ? (
          <button
            type="button"
            className="btn btn-primary"
            aria-expanded={isOpen}
            aria-controls={isOpen ? playerId : undefined}
            disabled={!online}
            onClick={() => {
              setSelectedMoment('Partida');
              toggle();
            }}
          >
            {isOpen ? <X size={15} aria-hidden="true" /> : <Play size={15} aria-hidden="true" />}
            {isOpen ? t('Cerrar vídeo') : t('Ver aquí')}
            {!online && <span className="video-offline-note">{t('Sin Internet')}</span>}
          </button>
        ) : item.youtube_game_url && (
          <VideoLink href={item.youtube_game_url} className="btn btn-primary">
            <Play size={15} />
            <span className="card-video-full">{t('Ver partida en YouTube (')}{formatTime(item.game_start_sec)})</span>
            <span className="card-video-short">YouTube ({formatTime(item.game_start_sec)})</span>
          </VideoLink>
        )}
        {item.moves_uci && (
          <button type="button" className="btn btn-ghost" onClick={() => onOpenBoard(item)}>
            <Eye size={14} />{' ' + t('Tablero')}
          </button>
        )}
        <button
          type="button"
          className="btn btn-ghost card-more-trigger"
          aria-label={t('Más acciones y detalles')}
          aria-expanded={moreOpen}
          aria-controls={moreId}
          onClick={() => setMoreOpen((open) => !open)}
        >⋯</button>
      </div>
      {isOpen && activeMoment && (
        <InlineVideoPlayer id={playerId} moments={moments} moment={activeMoment} onSelect={setSelectedMoment} />
      )}
      <div id={moreId} className="card-secondary-actions">
        {moments.length > 0 && item.youtube_game_url && (
          <VideoLink href={item.youtube_game_url} className="btn btn-ghost">
            <ExternalLink size={14} />{' ' + t('Partida en YouTube (')}{formatTime(item.game_start_sec)})
          </VideoLink>
        )}
        {hasAnalysis && (
          <button
            type="button"
            className="btn btn-secondary"
            disabled={!online}
            onClick={() => {
              setSelectedMoment('Análisis');
              open();
            }}
          >
            <Sparkles size={14} aria-hidden="true" />{' ' + t('Ver análisis aquí')}
          </button>
        )}
        {item.youtube_analysis_url && (
          <VideoLink
            href={item.youtube_analysis_url}
            className="btn btn-ghost"
          >
            <ExternalLink size={14} />{' ' + t('Análisis en YouTube (')}{formatTime(item.analysis_start_sec)})
          </VideoLink>
        )}
        {item.youtube_intro_url && (
          <VideoLink
            href={item.youtube_intro_url}
            className="btn btn-ghost"
            title={t('Ir a la introducción educativa antes de la partida')}
          >
            Intro ({formatTime(item.introduction_start_sec)})
          </VideoLink>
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
