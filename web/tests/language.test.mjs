import assert from 'node:assert/strict';
import { test } from 'node:test';
import { catalogNote, episodeStatusLabel, repertoireLineLabel } from '../src/i18n/catalogText.ts';
import { translator } from '../src/i18n/messages.ts';

const spanish = translator('es');
const english = translator('en');

test('los mensajes dinámicos conservan sus valores en ambos idiomas', () => {
  const values = { file: 'catalog.json', status: 404 };
  const key = 'No se pudo cargar {file} ({status}).';
  assert.equal(spanish(key, values), 'No se pudo cargar catalog.json (404).');
  assert.equal(english(key, values), 'Could not load catalog.json (404).');
  assert.equal(english('Hasta {max}', { max: 0 }), 'Up to 0');
});

test('la interfaz localiza las líneas guardadas sin cambiar nombres personales ni preferencias', () => {
  const legacy = Object.freeze({
    id: 'custom-1',
    label: 'Defensa Caro-Kann (Negras, 600–1000)',
    family_es: 'Defensa Caro-Kann',
    family_en: 'Caro-Kann Defense',
    hikaru_color: 'black',
    min_opp_elo: 600,
    max_opp_elo: 1000,
  });
  assert.equal(repertoireLineLabel(legacy, 'en', english), 'Caro-Kann Defense (Black, 600–1000)');
  assert.equal(repertoireLineLabel(legacy, 'es', spanish), legacy.label);
  assert.equal(repertoireLineLabel({ ...legacy, label: 'Mi línea' }, 'en', english), 'Mi línea');
});

test('se traducen estados de episodios y notas de auditoría con marcas variables', () => {
  assert.equal(episodeStatusLabel('audited', english), 'Audited');
  assert.equal(episodeStatusLabel('pending_review', english), 'Pending review');
  const note = 'Partida abortada/sin avance real detectada por CV (max_dep=2, first_move_sec=55).';
  assert.match(catalogNote(note, 'en', english), /aborted game.*max_dep=2, first_move_sec=55/);
  assert.equal(catalogNote(note, 'es', spanish), note);
  assert.equal(catalogNote('Original source note', 'en', english), 'Original source note');
});
