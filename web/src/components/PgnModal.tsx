import { useLanguage } from '../i18n/LanguageProvider';
import { useContext, useEffect, useMemo, useRef, useState } from 'react';
import { Chess } from 'chess.js';
import type { Key } from '@lichess-org/chessground/types';
import { ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight, Download, Play, RotateCw, X } from 'lucide-react';
import type { Appearance } from '../types';
import { exportAppearancesPgn, formatTime } from '../utils/chessHelpers';
import { ChessgroundBoard } from './ChessgroundBoard';
import { CopyPositionLink } from './CopyPositionLink';
import { VideoLink } from './VideoLink';
import { OnlineContext } from '../utils/connection';

interface PgnModalProps {
  item: Appearance | null;
  onClose: () => void;
}

export function PgnModal({ item, onClose }: PgnModalProps) {
  const { t, localized } = useLanguage();
  const online = useContext(OnlineContext);
  const dialogRef = useRef<HTMLDialogElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  const [ply, setPly] = useState(0);
  const [orientation, setOrientation] = useState<'white' | 'black'>('white');

  const timeline = useMemo(() => {
    if (!item?.moves_uci) return [{ fen: new Chess().fen(), lastMove: undefined as [Key, Key] | undefined }];
    const c = new Chess();
    const out: { fen: string; lastMove?: [Key, Key] }[] = [{ fen: c.fen() }];
    for (const uci of item.moves_uci.split(/\s+/).filter(Boolean)) {
      const from = uci.slice(0, 2);
      const to = uci.slice(2, 4);
      const promotion = uci.length > 4 ? uci[4] : undefined;
      try {
        c.move({ from, to, promotion });
        out.push({ fen: c.fen(), lastMove: [from as Key, to as Key] });
      } catch {
        break;
      }
    }
    return out;
  }, [item]);

  const sanList = useMemo(
    () => (item?.moves_san ? item.moves_san.split(/\s+/).filter(Boolean) : []),
    [item]
  );

  useEffect(() => {
    if (!item) return;
    setOrientation(item.hikaru_color === 'black' ? 'black' : 'white');
    setPly(Math.min(item.opening_depth_ply || 8, timeline.length - 1));
  }, [item, timeline.length]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!item || !dialog) return;
    const previouslyFocused = document.activeElement;
    dialog.showModal();
    closeRef.current?.focus();
    return () => {
      dialog.close();
      if (previouslyFocused instanceof HTMLElement) previouslyFocused.focus();
    };
  }, [item]);

  if (!item) return null;
  const current = timeline[Math.min(ply, timeline.length - 1)];

  return (
    <dialog
      ref={dialogRef}
      className="modal-backdrop"
      aria-labelledby="pgn-title"
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
      onKeyDown={(event) => {
        if (event.key === 'ArrowLeft') setPly((p) => Math.max(0, p - 1));
        if (event.key === 'ArrowRight') setPly((p) => Math.min(timeline.length - 1, p + 1));
      }}
    >
      <div className="modal-box">
        <div className="modal-header">
          <div>
            <div className="ep-pill">Ep. {item.episode_label} · {formatTime(item.game_start_sec)}</div>
            <h2 id="pgn-title">{localized(item.full_name_es, item.full_name_en) || t('Partida')}</h2>
            <div className="muted-sm">
              Hikaru ({item.hikaru_color === 'white' ? t('Blancas') : t('Negras')}, {item.hikaru_elo ?? '?'}) vs{' '}
              {item.opponent_username || t('Rival')} ({item.opponent_elo ?? '?'}) · {item.result || '*'}
            </div>
          </div>
          <button ref={closeRef} type="button" className="icon-btn" onClick={onClose} aria-label={t('Cerrar')}>
            <X size={18} />
          </button>
        </div>

        <div className="modal-body">
          <div className="modal-board-col">
            <ChessgroundBoard
              fen={current.fen}
              orientation={orientation}
              lastMove={current.lastMove}
            />
            <div className="board-controls">
              <button type="button" className="btn btn-ghost" onClick={() => setPly(0)} aria-label={t('Primera posición')}><ChevronsLeft size={16} /></button>
              <button type="button" className="btn btn-ghost" onClick={() => setPly((p) => Math.max(0, p - 1))} aria-label={t('Jugada anterior')}><ChevronLeft size={16} /></button>
              <span className="ply-counter" role="status">{t('Jugada') + ' '}{ply} / {timeline.length - 1}</span>
              <button type="button" className="btn btn-ghost" onClick={() => setPly((p) => Math.min(timeline.length - 1, p + 1))} aria-label={t('Jugada siguiente')}><ChevronRight size={16} /></button>
              <button type="button" className="btn btn-ghost" onClick={() => setPly(timeline.length - 1)} aria-label={t('Última posición')}><ChevronsRight size={16} /></button>
              <button
                type="button"
                className="btn btn-ghost"
                onClick={() => setOrientation((o) => (o === 'white' ? 'black' : 'white'))}
                aria-label={t('Girar tablero')}
              >
                <RotateCw size={15} />
              </button>
            </div>
            <CopyPositionLink fen={current.fen} orientation={orientation} />
          </div>

          <div className="modal-moves-col">
            <div className="modal-moves-list">
              {sanList.map((san, idx) => (
                <button
                  key={idx}
                  type="button"
                  aria-current={ply === idx + 1 ? 'step' : undefined}
                  className={`move-chip ${ply === idx + 1 ? 'active' : ''}`}
                  onClick={() => setPly(idx + 1)}
                >
                  {idx % 2 === 0 ? `${Math.floor(idx / 2) + 1}. ` : ''}
                  {san}
                </button>
              ))}
            </div>

            {!online && item.youtube_game_url && (
              <p className="muted-sm" role="status">{t('Sin conexión. El vídeo de YouTube requiere Internet.')}</p>
            )}
            <div className="modal-footer-actions">
              {item.youtube_game_url && (
                <VideoLink href={item.youtube_game_url} className="btn btn-primary">
                  <Play size={15} />{' ' + t('Ver en YouTube (')}{formatTime(item.game_start_sec)})
                </VideoLink>
              )}
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => exportAppearancesPgn([item], `slowkaru_${item.episode_label.replace('#', 'ep')}_g${item.appearance_order}.pgn`)}
              >
                <Download size={14} />{' ' + t('Descargar PGN')}
              </button>
            </div>
          </div>
        </div>
      </div>
    </dialog>
  );
}
