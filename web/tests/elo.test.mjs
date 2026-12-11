import assert from 'node:assert/strict';
import { test } from 'node:test';
import { ALL_ELO, eloBands, matchesElo, parseEloRange } from '../src/utils/elo.ts';

test('los tramos de 200 cubren las puntuaciones de los rivales sin solaparse', () => {
  const games = [1000, 999, 800, null, 1199, 1200, 484].map((opponent_elo) => ({ opponent_elo }));
  const bands = eloBands(games);
  assert.deepEqual(bands, [
    { min: 400, max: 599 },
    { min: 800, max: 999 },
    { min: 1000, max: 1199 },
    { min: 1200, max: 1399 },
  ]);
  assert.equal(bands.filter((band) => matchesElo(1000, band)).length, 1);
  assert.equal(matchesElo(1000, bands[1]), false);
});

test('un rango personalizado incluye ambos límites y admite un límite abierto', () => {
  assert.deepEqual(parseEloRange('', ''), ALL_ELO);
  assert.deepEqual(parseEloRange(' 850 ', '949'), { min: 850, max: 949 });
  assert.deepEqual(parseEloRange('', '1000'), { min: null, max: 1000 });
  assert.equal(matchesElo(850, { min: 850, max: 949 }), true);
  assert.equal(matchesElo(949, { min: 850, max: 949 }), true);
  assert.equal(matchesElo(950, { min: 850, max: 949 }), false);
  assert.equal(matchesElo(null, { min: 850, max: 949 }), false);
  assert.equal(matchesElo(null, ALL_ELO), true);
});

test('los límites rechazados no se aplican al catálogo', () => {
  for (const [min, max] of [['950', '850'], ['-1', '800'], ['800.5', '1000'], ['1e3', '1200'], ['9007199254740992', '']]) {
    assert.equal(parseEloRange(min, max), null);
  }
});
