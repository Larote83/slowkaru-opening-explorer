import { Chess } from 'chess.js';

export interface SharedPosition {
  fen: string;
  orientation: 'white' | 'black';
}

export function makePositionLink(pageUrl: string, { fen, orientation }: SharedPosition): string {
  const url = new URL('.', pageUrl);
  const params = new URLSearchParams({ fen });
  if (orientation === 'black') params.set('orientation', 'black');
  url.hash = params.toString();
  return url.href;
}

export function readPositionLink(fragment: string): SharedPosition | 'invalid' | null {
  const params = new URLSearchParams(fragment.replace(/^#/, ''));
  const fen = params.get('fen');
  if (fen === null) return null;

  // Links carry all six FEN fields, including the move counters.
  if (fen.trim().split(/\s+/).length !== 6) return 'invalid';
  try {
    return {
      fen: new Chess(fen).fen(),
      orientation: params.get('orientation') === 'black' ? 'black' : 'white',
    };
  } catch {
    return 'invalid';
  }
}
