import { catalogNote, episodeStatusLabel } from '../i18n/catalogText';
import { useLanguage } from '../i18n/LanguageProvider';
import { useMemo, useState } from 'react';
import { ChevronDown, ChevronRight, ExternalLink, Play } from 'lucide-react';
import type { Appearance, Episode } from '../types';
import { formatDuration, formatTime } from '../utils/chessHelpers';
import { GameCard } from './GameCard';
import { VideoLink } from './VideoLink';

interface EpisodesTabProps {
  episodes: Episode[];
  appearances: Appearance[];
  onOpenBoard: (item: Appearance) => void;
}

export function EpisodesTab({ episodes, appearances, onOpenBoard }: EpisodesTabProps) {
  const { t, language } = useLanguage();
  const [search, setSearch] = useState('');
  const [expanded, setExpanded] = useState<Record<string, boolean>>(() => {
    const init: Record<string, boolean> = {};
    if (episodes[0]) init[episodes[0].video_id] = true;
    return init;
  });

  const appsByVideo = useMemo(() => {
    const map = new Map<string, Appearance[]>();
    for (const a of appearances) {
      const list = map.get(a.video_id) || [];
      list.push(a);
      map.set(a.video_id, list);
    }
    return map;
  }, [appearances]);

  const filteredEpisodes = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return episodes;
    return episodes.filter((e) => {
      const epApps = appsByVideo.get(e.video_id) || [];
      const hay = [
        e.episode_label,
        e.title,
        e.video_id,
        e.published_at,
        ...epApps.map((a) => `${a.full_name_es || ''} ${a.full_name_en || ''} ${a.eco || ''}`),
      ]
        .filter(Boolean)
        .join(' ')
        .toLowerCase();
      return hay.includes(q);
    });
  }, [episodes, appsByVideo, search]);

  function toggle(vid: string) {
    setExpanded((prev) => ({ ...prev, [vid]: !prev[vid] }));
  }

  return (
    <section className="episodes-section">
      <div className="panel">
        <div className="panel-title-row">
          <h2>{t('Explorador de episodios (')}{filteredEpisodes.length} / {episodes.length})</h2>
          <input
            className="ep-search-input"
            aria-label={t('Filtrar episodios')}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={t('Filtrar por número, título, apertura o fecha...')}
          />
        </div>

        <div className="episodes-list">
          {filteredEpisodes.map((ep) => {
            const epApps = appsByVideo.get(ep.video_id) || [];
            const playedCnt = epApps.filter((a) => a.appearance_type === 'played').length;
            const matchedCnt = epApps.filter((a) => a.game_uid !== null).length;
            const isOpen = !!expanded[ep.video_id];

            return (
              <div key={ep.video_id} className="episode-accordion">
                <button
                  type="button"
                  className="episode-row-btn"
                  aria-expanded={isOpen}
                  onClick={() => toggle(ep.video_id)}
                >
                  <span className="ep-chevron">
                    {isOpen ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
                  </span>
                  <span className="ep-pill">{ep.episode_label || '?'}</span>
                  <span className="ep-title-text">{ep.title}</span>
                  <span className="ep-meta-pills">
                    <span className="badge badge-muted">{ep.published_at || '—'}</span>
                    <span className="badge badge-muted">{formatDuration(ep.duration_sec)}</span>
                    <span className="badge badge-info">
                      {matchedCnt}/{playedCnt}{' ' + t('emparejadas')}
                    </span>
                    {ep.in_official_playlist === 0 && (
                      <span className="badge badge-warn">{t('Fuera de playlist oficial')}</span>
                    )}
                  </span>
                </button>

                {isOpen && (
                  <div className="episode-body">
                    <div className="episode-subbar">
                      <VideoLink
                        href={ep.url}
                        className="btn btn-ghost btn-xs"
                      >
                        <Play size={13} />{' ' + t('Abrir vídeo completo en YouTube') + ' '}<ExternalLink size={12} />
                      </VideoLink>
                      <span className="muted-sm">
                        {t('Estado procesamiento:') + ' '}<b>{episodeStatusLabel(ep.processing_status, t)}</b>{' ' + t('· Verificación:') + ' '}<b>{episodeStatusLabel(ep.verification_status, t)}</b>
                      </span>
                      {ep.notes && <span className="muted-sm">{t('Nota:') + ' '}{catalogNote(ep.notes, language, t)}</span>}
                    </div>

                    {epApps.length === 0 ? (
                      <div className="muted-sm">{t('Sin apariciones registradas.')}</div>
                    ) : (
                      <div className="cards-grid">
                        {epApps.map((a) => (
                          <div key={a.appearance_id} className="ep-game-wrapper">
                            <div className="ep-order-label">
                              {t('Aparición #')}{a.appearance_order}{' ' + t('· Inicio') + ' '}{formatTime(a.game_start_sec)}
                            </div>
                            <GameCard item={a} onOpenBoard={onOpenBoard} />
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
