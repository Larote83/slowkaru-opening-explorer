import { useLanguage } from '../i18n/LanguageProvider';
import { createContext, useContext, useEffect, useRef, useState, type PropsWithChildren } from 'react';
import { ExternalLink } from 'lucide-react';
import { formatTime } from '../utils/chessHelpers';
import { OnlineContext } from '../utils/connection';
import { VideoLink } from './VideoLink';

interface ActivePlayer {
  activeId: string | null;
  setActiveId: React.Dispatch<React.SetStateAction<string | null>>;
}

const ActivePlayerContext = createContext<ActivePlayer | null>(null);

export function InlineVideoProvider({ children }: PropsWithChildren) {
  const [activeId, setActiveId] = useState<string | null>(null);
  return <ActivePlayerContext.Provider value={{ activeId, setActiveId }}>{children}</ActivePlayerContext.Provider>;
}

export function useInlineVideo(id: string) {
  const player = useContext(ActivePlayerContext);
  const online = useContext(OnlineContext);
  if (!player) throw new Error('InlineVideoProvider is missing');

  const { activeId, setActiveId } = player;
  const isOpen = online && activeId === id;

  useEffect(() => {
    if (!isOpen) return;
    return () => setActiveId((active) => active === id ? null : active);
  }, [id, isOpen, setActiveId]);

  return {
    online,
    isOpen,
    open: () => setActiveId(id),
    toggle: () => setActiveId((active) => active === id ? null : id),
  };
}

export interface VideoMoment {
  label: 'Partida' | 'Análisis';
  seconds: number;
  href: string;
  embedUrl: string;
}

interface InlineVideoPlayerProps {
  id: string;
  moments: VideoMoment[];
  moment: VideoMoment;
  onSelect: (label: VideoMoment['label']) => void;
}

export function InlineVideoPlayer({ id, moments, moment, onSelect }: InlineVideoPlayerProps) {
  const { t } = useLanguage();
  const section = useRef<HTMLElement>(null);
  const momentTitle = `${t(moment.label)} · ${formatTime(moment.seconds)}`;

  useEffect(() => {
    section.current?.scrollIntoView({ block: 'nearest' });
  }, []);

  return (
    <section ref={section} id={id} className="card-inline-video" aria-label={t('Vídeo en la ficha')}>
      {moments.length > 1 ? (
        <div className="card-video-moments" role="group" aria-label={t('Punto de inicio del vídeo')}>
          {moments.map(({ label, seconds }) => (
            <button
              key={label}
              type="button"
              className={`btn ${label === moment.label ? 'btn-secondary' : 'btn-ghost'}`}
              aria-pressed={label === moment.label}
              onClick={() => onSelect(label)}
            >
              {t(label)} · {formatTime(seconds)}
            </button>
          ))}
        </div>
      ) : <p className="muted-sm">{momentTitle}</p>}
      <iframe
        src={moment.embedUrl}
        title={`YouTube · ${momentTitle}`}
        allow="autoplay; encrypted-media; picture-in-picture"
        allowFullScreen
        referrerPolicy="strict-origin-when-cross-origin"
      />
      <VideoLink href={moment.href} className="btn btn-ghost">
        <ExternalLink size={14} aria-hidden="true" />{' ' + t('Abrir en YouTube')}
      </VideoLink>
    </section>
  );
}
