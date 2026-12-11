import assert from 'node:assert/strict';
import { test } from 'node:test';
import { youtubeEmbedUrl } from '../src/utils/youtube.ts';

test('los inicios de partida y análisis conservan sus segundos y permiten reproducción integrada en iPhone', () => {
  for (const seconds of [0, 56, 358]) {
    const url = new URL(youtubeEmbedUrl('oDxyc6i0Jgo', seconds));
    assert.equal(url.origin, 'https://www.youtube-nocookie.com');
    assert.equal(url.pathname, '/embed/oDxyc6i0Jgo');
    assert.equal(url.searchParams.get('start'), String(seconds));
    assert.equal(url.searchParams.get('playsinline'), '1');
    assert.equal(url.searchParams.get('autoplay'), '1');
  }
});

test('los vídeos sin identificador o sin marca válida no crean un reproductor', () => {
  for (const seconds of [null, -1, 0.5, Infinity, NaN]) {
    assert.equal(youtubeEmbedUrl('oDxyc6i0Jgo', seconds), null);
  }
  assert.equal(youtubeEmbedUrl('https://example.org/', 0), null);
  assert.equal(youtubeEmbedUrl('aBcD_e-FjK1', 42) !== null, true);
});
