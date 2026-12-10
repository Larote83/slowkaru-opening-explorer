import { useEffect, useMemo, useState } from 'react';
import { Chess } from 'chess.js';
import type { Key } from 'chessground/types';
import { ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight, Download, Play, RotateCw, X } from 'lucide-react';
import type { Appearance } from '../types';
import { exportAppearancesPgn, formatTime } from '../utils/chessHelpers';
import { ChessgroundBoard } from './ChessgroundBoard';

interface PgnModalProps {
  item: Appearance | null;
  onClose: () => void;
}

export function PgnModal({ item, onClose }: PgnModalProps) {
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
    if (!item) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
      if (e.key === 'ArrowLeft') setPly((p) => Math.max(0, p - 1));
      if (e.key === 'ArrowRight') setPly((p) => Math.min(timeline.length - 1, p + 1));
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [item, onClose, timeline.length]);

  if (!item) return null;
  const current = timeline[Math.min(ply, timeline.length - 1)];

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-box" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div>
            <div className="ep-pill">Ep. {item.episode_label} · {formatTime(item.game_start_sec)}</div>
            <h3>{item.full_name_es || item.full_name_en || 'Partida'}</h3>
            <div className="muted-sm">
              Hikaru ({item.hikaru_color === 'white' ? 'Blancas' : 'Negras'}, {item.hikaru_elo ?? '?'}) vs{' '}
              {item.opponent_username || 'Rival'} ({item.opponent_elo ?? '?'}) · {item.result || '*'}
            </div>
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Cerrar">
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
              <button type="button" className="btn btn-ghost" onClick={() => setPly(0)}><ChevronsLeft size={16} /></button>
              <button type="button" className="btn btn-ghost" onClick={() => setPly((p) => Math.max(0, p - 1))}><ChevronLeft size={16} /></button>
              <span className="ply-counter">Jugada {ply} / {timeline.length - 1}</span>
              <button type="button" className="btn btn-ghost" onClick={() => setPly((p) => Math.min(timeline.length - 1, p + 1))}><ChevronRight size={16} /></button>
              <button type="button" className="btn btn-ghost" onClick={() => setPly(timeline.length - 1)}><ChevronsRight size={16} /></button>
              <button
                type="button"
                className="btn btn-ghost"
                onClick={() => setOrientation((o) => (o === 'white' ? 'black' : 'white'))}
                title="Girar tablero"
              >
                <RotateCw size={15} />
              </button>
            </div>
          </div>

          <div className="modal-moves-col">
            <div className="modal-moves-list">
              {sanList.map((san, idx) => (
                <button
                  key={idx}
                  type="button"
                  className={`move-chip ${ply === idx + 1 ? 'active' : ''}`}
                  onClick={() => setPly(idx + 1)}
                >
                  {idx % 2 === 0 ? `${Math.floor(idx / 2) + 1}. ` : ''}
                  {san}
                </button>
              ))}
            </div>

            <div className="modal-footer-actions">
              {item.youtube_game_url && (
                <a href={item.youtube_game_url} target="_blank" rel="noopener noreferrer" className="btn btn-primary">
                  <Play size={15} /> Ver en YouTube ({formatTime(item.game_start_sec)})
                </a>
              )}
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => exportAppearancesPgn([item], `slowkaru_${item.episode_label.replace('#', 'ep')}_g${item.appearance_order}.pgn`)}
              >
                <Download size={14} /> Descargar PGN
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
