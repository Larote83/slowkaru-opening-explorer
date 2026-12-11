import { Chess, type Move } from 'chess.js';
import type { Appearance, RepertoireItem } from '../types';
import { canonicalEpd, INDEX_MAX_PLY } from './chessHelpers.ts';
import { matchesElo } from './elo.ts';

export interface RepertoireCard {
  game: Appearance;
  answer: Move;
  id: string;
}

export function repertoireMatches(
  appearances: readonly Appearance[],
  lines: readonly RepertoireItem[],
  ignoreEloLimit: boolean,
): Appearance[] {
  return appearances.filter((game) =>
    game.appearance_type === 'played' && game.game_uid !== null && lines.some((line) =>
      line.family_en === game.family_en && line.hikaru_color === game.hikaru_color &&
      (ignoreEloLimit || matchesElo(game.opponent_elo, { min: line.min_opp_elo, max: line.max_opp_elo })),
    ),
  );
}

const CARDS_PER_GAME = 3;

export function repertoireCards(games: readonly Appearance[]): RepertoireCard[] {
  const cards: RepertoireCard[] = [];
  const seen = new Set<string>();

  for (const game of games) {
    if (!game.moves_uci || game.hikaru_color === 'unknown') continue;

    const board = new Chess();
    const color = game.hikaru_color === 'white' ? 'w' : 'b';
    const moves = game.moves_uci.trim().split(/\s+/).slice(0, INDEX_MAX_PLY);
    // Include the move that completes the named opening when it was Hikaru's turn.
    const start = Math.max(0, (game.opening_depth_ply ?? 5) - 1);
    const openingCards: RepertoireCard[] = [];
    let lastHikaruMove: RepertoireCard | undefined;

    try {
      for (const [ply, uci] of moves.entries()) {
        const epd = canonicalEpd(board);
        const answer = board.move(uci);
        if (answer.color !== color) continue;

        lastHikaruMove = { game, answer, id: `${epd} ${answer.lan}` };
        if (ply >= start) openingCards.push(lastHikaruMove);
        if (openingCards.length === CARDS_PER_GAME) break;
      }
    } catch {
      // Only positions before the invalid move can be used.
    }

    if (openingCards.length === 0 && lastHikaruMove) openingCards.push(lastHikaruMove);
    for (const card of openingCards) {
      if (seen.has(card.id)) continue;
      cards.push(card);
      seen.add(card.id);
    }
  }

  return cards;
}
