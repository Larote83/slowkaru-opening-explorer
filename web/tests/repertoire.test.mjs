import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { Chess } from 'chess.js';
import { repertoireCards, repertoireMatches } from '../src/utils/repertoire.ts';

const spanish = {
  family_en: 'Ruy Lopez',
  hikaru_color: 'white',
  min_opp_elo: 600,
  max_opp_elo: 1000,
};

const spanishGame = {
  game_uid: 'spanish',
  appearance_type: 'played',
  family_en: spanish.family_en,
  hikaru_color: spanish.hikaru_color,
  opponent_elo: 1000,
  opening_depth_ply: 5,
  moves_uci: 'e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5a4 g8f6 e1g1 f8e7',
};

test('las tarjetas usan las aperturas, colores y límites de ELO guardados', () => {
  const below = { ...spanishGame, game_uid: 'below', opponent_elo: 599 };
  const above = { ...spanishGame, game_uid: 'above', opponent_elo: 1001 };
  const black = { ...spanishGame, game_uid: 'black', hikaru_color: 'black' };
  const other = { ...spanishGame, game_uid: 'other', family_en: 'Vienna Game' };
  const example = { ...spanishGame, game_uid: null };
  const games = [spanishGame, below, above, black, other, example];
  const vienna = { ...spanish, family_en: other.family_en };
  assert.deepEqual(repertoireMatches(games, [spanish, spanish], false), [spanishGame]);
  assert.deepEqual(repertoireMatches(games, [spanish], true), [spanishGame, below, above]);
  assert.deepEqual(repertoireMatches(games, [spanish, vienna], false), [spanishGame, other]);
  assert.deepEqual(repertoireMatches(games, [], false), []);
});

test('la tarjeta inicial repasa la jugada de apertura y revela el tablero resultante', () => {
  const cards = repertoireCards([spanishGame]);
  assert.deepEqual(cards.map(({ answer }) => answer.san), ['Bb5', 'Ba4', 'O-O']);
  const board = new Chess(cards[0].answer.before);
  assert.equal(board.turn(), 'w');
  board.move('Bb5');
  assert.equal(board.fen(), cards[0].answer.after);

  const black = { ...spanishGame, hikaru_color: 'black', opening_depth_ply: 6 };
  const blackCards = repertoireCards([black]);
  assert.deepEqual(blackCards.map(({ answer }) => answer.san), ['a6', 'Nf6', 'Be7']);
  assert.equal(new Chess(blackCards[0].answer.before).turn(), 'b');
});

test('se evitan tarjetas duplicadas y se conserva la otra jugada de una misma posición', () => {
  const copy = { ...spanishGame, game_uid: 'copy' };
  const alternate = {
    ...spanishGame, game_uid: 'alternate', moves_uci: 'e2e4 e7e5 g1f3 b8c6 f1c4',
  };
  const cards = repertoireCards([spanishGame, copy, alternate]);
  assert.deepEqual(cards.map(({ answer }) => answer.san), ['Bb5', 'Ba4', 'O-O', 'Bc4']);
  assert.equal(cards[0].answer.before, cards[3].answer.before);
});

test('los historiales cortos o incompletos aportan solo jugadas reproducibles', () => {
  const short = { ...spanishGame, hikaru_color: 'black', moves_uci: 'e2e4 e7e5 g1f3' };
  const invalid = { ...short, moves_uci: 'e2e4 e7e9' };
  assert.deepEqual(repertoireCards([short, invalid]).map(({ answer }) => answer.san), ['e5']);
});

test('el repertorio de ejemplo conserva su rango y permite ampliarlo al repasar', () => {
  const { appearances } = JSON.parse(readFileSync(new URL('../public/data/catalog.json', import.meta.url), 'utf8'));
  const caro = { ...spanish, family_en: 'Caro-Kann Defense', hikaru_color: 'black' };
  const strict = repertoireCards(repertoireMatches(appearances, [spanish, caro], false));
  assert.ok(strict.length > 0);
  assert.ok(strict.every(({ game }) => game.family_en === caro.family_en && game.opponent_elo >= 600 && game.opponent_elo <= 1000));
  const allElo = repertoireCards(repertoireMatches(appearances, [spanish, caro], true));
  assert.ok(allElo.some(({ game }) => game.family_en === spanish.family_en && game.opponent_elo > 1000));
});
