import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { Chess } from 'chess.js';
import { ALL_ELO } from '../src/utils/elo.ts';
import { pickTrainingQuestion, trainingCandidates } from '../src/utils/training.ts';

const sample = {
  appearance_id: 1,
  appearance_type: 'played',
  game_uid: 'test',
  hikaru_color: 'black',
  opponent_elo: 999,
  moves_uci: 'e2e4 c7c5 g1f3 d7d6 d2d4 c5d4',
  episode_label: '#1',
  youtube_game_url: null,
};

test('la pregunta contiene la jugada real de Hikaru y respeta los límites de ELO', () => {
  const white = { ...sample, appearance_id: 2, hikaru_color: 'white', opponent_elo: 1000 };
  const skipped = { ...sample, appearance_id: 3, appearance_type: 'aborted' };
  const range = { min: 800, max: 999 };
  const questions = trainingCandidates([sample, white, skipped], range);
  const question = pickTrainingQuestion(questions);
  assert.equal(questions.length, 1);
  assert.equal(question.game.appearance_id, sample.appearance_id);
  assert.equal(new Chess(question.fen).turn(), 'b');
  assert.equal(question.answer.san, 'cxd4');
  assert.equal(question.answer.lan, 'c5d4');
  assert.equal(pickTrainingQuestion(questions, question), null);
  assert.equal(pickTrainingQuestion(trainingCandidates([sample], { min: 1000, max: null })), null);
});

test('la baraja permite practicar ambos colores y pasar a otra posición', () => {
  const white = { ...sample, appearance_id: 2, hikaru_color: 'white' };
  const questions = trainingCandidates([sample, white], ALL_ELO);
  const first = pickTrainingQuestion(questions);
  const second = pickTrainingQuestion(questions, first);
  assert.notEqual(first.id, second.id);
  assert.equal(first.game.hikaru_color === 'white' ? 'w' : 'b', new Chess(first.fen).turn());
  assert.equal(second.game.hikaru_color === 'white' ? 'w' : 'b', new Chess(second.fen).turn());
});

test('al pasar de pregunta se evita repetir la misma posición de otra partida', () => {
  const other = { ...sample, appearance_id: 2, game_uid: 'other', moves_uci: 'e2e4 c7c5 g1f3 d7d6 d2d4 g8f6' };
  const candidates = trainingCandidates([sample, other], ALL_ELO);
  assert.equal(candidates.length, 2);
  assert.equal(pickTrainingQuestion(candidates, pickTrainingQuestion(candidates)), null);
});

test('se pueden usar partidas cortas y se descartan historiales que no se pueden reproducir', () => {
  const short = { ...sample, moves_uci: 'e2e4 c7c5' };
  assert.equal(pickTrainingQuestion(trainingCandidates([short], ALL_ELO)).answer.san, 'c5');
  const malformed = { ...sample, moves_uci: 'e2e4 e7e9' };
  assert.equal(pickTrainingQuestion(trainingCandidates([malformed], ALL_ELO)), null);
});

test('el catálogo aporta preguntas de apertura para cada tramo con partidas', () => {
  const catalog = JSON.parse(readFileSync(new URL('../public/data/catalog.json', import.meta.url), 'utf8'));
  const all = trainingCandidates(catalog.appearances, ALL_ELO);
  assert.ok(all.some(({ game }) => game.hikaru_color === 'white'));
  assert.ok(all.some(({ game }) => game.hikaru_color === 'black'));
  const brackets = new Set(all
    .map(({ game }) => game.opponent_elo)
    .filter((elo) => elo !== null)
    .map((elo) => Math.floor(elo / 200) * 200));
  assert.ok(brackets.size > 0);
  for (const min of brackets) {
    assert.ok(pickTrainingQuestion(trainingCandidates(catalog.appearances, { min, max: min + 199 })));
  }
});
