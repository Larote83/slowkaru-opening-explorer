import { Chess, type Move } from 'chess.js';
import type { Appearance } from '../types';
import { canonicalEpd, INDEX_MAX_PLY } from './chessHelpers.ts';
import { matchesElo, type EloRange } from './elo.ts';

type TrainingGame = Pick<Appearance,
  'appearance_id' | 'appearance_type' | 'game_uid' | 'hikaru_color' | 'opponent_elo' |
  'moves_uci' | 'episode_label' | 'youtube_game_url'
>;

interface TrainingCandidate {
  game: TrainingGame;
  moves: string[];
  ply: number;
}

export interface TrainingQuestion {
  id: string;
  game: TrainingGame;
  fen: string;
  answer: Move;
}

export function trainingCandidates(games: Iterable<TrainingGame>, range: EloRange): TrainingCandidate[] {
  const candidates: TrainingCandidate[] = [];
  for (const game of games) {
    if (game.appearance_type !== 'played' || !game.game_uid || !game.moves_uci ||
      game.hikaru_color === 'unknown' || !matchesElo(game.opponent_elo, range)) continue;

    const moves = game.moves_uci.trim().split(/\s+/);
    const turn = game.hikaru_color === 'white' ? 0 : 1;
    // Show early opening positions with some context, including a turn in short games.
    const first = moves.length > turn + 4 ? turn + 4 : turn;
    for (let ply = first; ply < Math.min(INDEX_MAX_PLY, moves.length); ply += 2) {
      candidates.push({ game, moves, ply });
    }
  }
  return candidates;
}

export function pickTrainingQuestion(candidates: TrainingCandidate[], previous?: TrainingQuestion): TrainingQuestion | null {
  const start = Math.floor(Math.random() * candidates.length);
  const previousPosition = previous && canonicalEpd(new Chess(previous.fen));
  for (let offset = 0; offset < candidates.length; offset++) {
    const { game, moves, ply } = candidates[(start + offset) % candidates.length];
    const id = `${game.appearance_id}:${ply}`;
    if (id === previous?.id) continue;

    try {
      const board = new Chess();
      for (const move of moves.slice(0, ply)) board.move(move);
      if (previousPosition && canonicalEpd(board) === previousPosition) continue;
      const fen = board.fen();
      const answer = board.move(moves[ply]);
      return { id, game, fen, answer };
    } catch {
      // This record cannot provide a playable question.
    }
  }
  return null;
}
