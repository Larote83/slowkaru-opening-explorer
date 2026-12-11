import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { Chess } from 'chess.js';
import { alignCollectionEco, canonicalEpd, filteredContinuations } from '../src/utils/chessHelpers.ts';

function play(moves) {
  const board = new Chess();
  for (const move of moves.split(' ')) board.move(move);
  return board;
}

test('EPD records en passant only when the capture is legal', () => {
  assert.match(canonicalEpd(play('e4')), / -$/);
  assert.match(canonicalEpd(play('e4 a6 e5 d5')), / d6$/);
  const pinned = new Chess('k3r3/8/8/3pP3/8/8/8/4K3 w - d6 0 1');
  assert.match(canonicalEpd(pinned), / -$/);
});

test('filtered continuations count transpositions, including only the provided games', () => {
  const first = play('Nf3 Nf6 g3 g6');
  const second = play('g3 g6 Nf3 Nf6');
  const epd = canonicalEpd(first);
  assert.equal(epd, canonicalEpd(second));
  const entry = { a: [1, 2], m: { Bg2: { u: 'f1g2', n: 1 }, d4: { u: 'd2d4', n: 1 } } };
  const games = [
    { appearance_id: 1, moves_uci: 'g1f3 g8f6 g2g3 g7g6 f1g2' },
    { appearance_id: 2, moves_uci: 'g2g3 g7g6 g1f3 g8f6 d2d4' },
  ];
  assert.deepEqual(filteredContinuations(epd, entry, games), [{ san: 'Bg2', n: 1 }, { san: 'd4', n: 1 }]);
  assert.deepEqual(filteredContinuations(epd, entry, games.slice(1)), [{ san: 'd4', n: 1 }]);
});

test('the downloadable PGN preserves moves and uses the catalog ECO for every game', () => {
  const catalog = JSON.parse(readFileSync(new URL('../public/data/catalog.json', import.meta.url), 'utf8'));
  const historical = readFileSync(new URL('../public/data/slowkaru_all.pgn', import.meta.url), 'utf8');
  const normalized = alignCollectionEco(historical, catalog.appearances);
  const splitGames = (pgn) => pgn.trimEnd().split(/\n\n(?=\[Event )/);
  const originals = splitGames(historical);
  const games = splitGames(normalized);
  assert.equal(games.length, catalog.coverage.appearances_played_matched);
  assert.equal(alignCollectionEco(normalized, catalog.appearances), normalized);
  const ecoByAppearance = new Map(catalog.appearances.map((app) => [`${app.video_id}/${app.appearance_order}`, app.eco]));
  for (const [i, game] of games.entries()) {
    const [, video] = game.match(/^\[SlowkaruVideoId "([^"]+)"\]/m);
    const [, order] = game.match(/^\[SlowkaruAppearanceOrder "(\d+)"\]/m);
    const classification = game.match(/^\[ECO "([^"]+)"\]/m)?.[1];
    assert.equal(classification, ecoByAppearance.get(`${video}/${order}`));
    assert.equal(game.split('\n\n')[1], originals[i].split('\n\n')[1]);
  }
});
