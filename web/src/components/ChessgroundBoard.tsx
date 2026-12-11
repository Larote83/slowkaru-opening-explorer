import { useEffect, useRef } from 'react';
import { Chessground } from '@lichess-org/chessground';
import type { Api } from '@lichess-org/chessground/api';
import type { Config } from '@lichess-org/chessground/config';
import type { Key } from '@lichess-org/chessground/types';
import { Chess } from 'chess.js';

interface ChessgroundBoardProps {
  fen: string;
  orientation: 'white' | 'black';
  interactive?: boolean;
  lastMove?: [Key, Key];
  onMove?: (from: string, to: string) => void;
}

function getDests(fen: string): Map<Key, Key[]> {
  const dests = new Map<Key, Key[]>();
  try {
    const c = new Chess(fen);
    for (const mv of c.moves({ verbose: true })) {
      const from = mv.from as Key;
      const to = mv.to as Key;
      const list = dests.get(from);
      if (list) list.push(to);
      else dests.set(from, [to]);
    }
  } catch {
    // ignore invalid FEN
  }
  return dests;
}

export function ChessgroundBoard({
  fen,
  orientation,
  interactive = false,
  lastMove,
  onMove,
}: ChessgroundBoardProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const apiRef = useRef<Api | null>(null);
  const onMoveRef = useRef(onMove);
  onMoveRef.current = onMove;

  useEffect(() => {
    if (!containerRef.current) return;
    const turnColor = fen.split(' ')[1] === 'b' ? 'black' : 'white';
    const cfg: Config = {
      fen,
      orientation,
      coordinates: true,
      turnColor,
      lastMove,
      movable: interactive
        ? {
            free: false,
            color: turnColor,
            dests: getDests(fen),
            showDests: true,
            events: {
              after: (orig, dest) => {
                onMoveRef.current?.(orig, dest);
              },
            },
          }
        : { free: false, color: undefined },
      draggable: { enabled: interactive, showGhost: true },
      selectable: { enabled: interactive },
      animation: { enabled: true, duration: 150 },
    };
    apiRef.current = Chessground(containerRef.current, cfg);
    return () => {
      apiRef.current?.destroy();
      apiRef.current = null;
    };
    // Mount once; updates flow through api.set below
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!apiRef.current) return;
    const turnColor = fen.split(' ')[1] === 'b' ? 'black' : 'white';
    apiRef.current.set({
      fen,
      orientation,
      turnColor,
      lastMove,
      movable: interactive
        ? {
            free: false,
            color: turnColor,
            dests: getDests(fen),
            showDests: true,
          }
        : { free: false, color: undefined },
      draggable: { enabled: interactive },
      selectable: { enabled: interactive },
    });
  }, [fen, orientation, interactive, lastMove]);

  return (
    <div className="cg-board-shell">
      <div ref={containerRef} className="cg-wrap-inner" />
    </div>
  );
}
