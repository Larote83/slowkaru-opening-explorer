import assert from 'node:assert/strict';
import { test } from 'node:test';
import { makePositionLink, readPositionLink } from '../src/utils/positionLink.ts';

const app = 'https://larote83.github.io/slowkaru-opening-explorer/';
const initialFen = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';

test('un enlace conserva el tablero, el turno, el enroque, la captura al paso y los contadores', () => {
  const input = {
    fen: 'r3k2r/pppp1ppp/8/3Pp3/8/8/PPP2PPP/R3K2R w KQkq e6 0 12',
    orientation: 'black',
  };
  const url = new URL(makePositionLink(app + 'index.html?origen=prueba#otro', input));
  assert.equal(url.origin + url.pathname, app);
  assert.equal(url.search, '');
  assert.deepEqual(readPositionLink(url.hash), input);

  const blackToMove = {
    fen: 'r3k2r/ppp2ppp/8/8/8/8/PPP2PPP/R3K2R b Qk - 5 16',
    orientation: 'white',
  };
  assert.deepEqual(readPositionLink(new URL(makePositionLink(app, blackToMove)).hash), blackToMove);
});

test('la apertura normal se mantiene y un enlace inválido se reconoce', () => {
  assert.deepEqual(readPositionLink(new URL(makePositionLink(app, { fen: initialFen, orientation: 'white' })).hash),
    { fen: initialFen, orientation: 'white' });
  assert.equal(readPositionLink(''), null);
  assert.equal(readPositionLink('#otro'), null);
  assert.equal(readPositionLink('#fen='), 'invalid');
  assert.equal(readPositionLink('#fen=mala+posicion+w+KQkq+-+0'), 'invalid');
  assert.equal(readPositionLink('#fen=8%2F8%2F8%2F8%2F8%2F8%2F8%2F8+w+-+-+0+1'), 'invalid');
});
