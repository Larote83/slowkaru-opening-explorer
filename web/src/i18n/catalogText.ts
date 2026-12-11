import type { RepertoireItem } from '../types';
import type { Language, Message, Translate } from './messages';

export const presetLabels = {
  'preset-ruy-lopez': 'Ruy López con blancas (600–1000)',
  'preset-vienna': 'Apertura Vienesa con blancas (600–1000)',
  'preset-caro-kann': 'Caro-Kann con negras contra e4 (600–1000)',
  'preset-kid': 'India de Rey con negras contra d4 (600–1000)',
} as const satisfies Record<string, Message>;

export function formatRepertoireLine(
  family: string, color: string, min: number | null, max: number | null,
): string {
  return `${family} (${color}${min || max ? `, ${min ?? 0}–${max ?? '∞'}` : ''})`;
}

export function repertoireLineLabel(line: RepertoireItem, language: Language, t: Translate): string {
  if (language === 'es') return line.label;

  const preset = presetLabels[line.id as keyof typeof presetLabels];
  if (preset === line.label) return t(preset);
  const white = line.hikaru_color === 'white';
  const { min_opp_elo: min, max_opp_elo: max } = line;
  if (line.id.startsWith('custom-') &&
      line.label === formatRepertoireLine(line.family_es, white ? 'Blancas' : 'Negras', min, max)) {
    return formatRepertoireLine(line.family_en, t(white ? 'Blancas' : 'Negras'), min, max);
  }

  return line.label;
}

const episodeStatuses = new Map<string, Message>([
  ['discovered', 'Detectado'],
  ['metadata_fetched', 'Metadatos obtenidos'],
  ['segmented', 'Segmentado'],
  ['matched', 'Emparejado'],
  ['audited', 'Auditado'],
  ['error', 'Error de procesamiento'],
  ['verified', 'Verificado'],
  ['partial', 'Verificación parcial'],
  ['pending_review', 'Pendiente de revisión'],
  ['conflict', 'Conflicto'],
]);

// The catalog includes a few original notes with no English field.
const noteMessages: readonly Message[] = [
  'Detectado en búsqueda de @GMHikaru; ausente de la playlist oficial.',
  'Numerado oficialmente como #39 en descripción pese a existir ya un #39 anterior (YISGS6hpLKg).',
  'Número de episodio #52 asignado por posición en playlist (52) y cronología entre #51 y #53; ausente en título y descripción.',
  'Ejemplo de tercero (Phil Gordon / PhilNoLimits) en 00:41–05:02 (incluye tramo final 04:44–05:02 fusionado tras auditoría visual audit_ep07_nf.jpg); no pertenece a ch355isgrt.',
];

export function episodeStatusLabel(status: string, t: Translate): string {
  const message = episodeStatuses.get(status);
  return message ? t(message) : status;
}

export function catalogNote(note: string, language: Language, t: Translate): string {
  if (language === 'es') return note;
  const message = noteMessages.find((candidate) => candidate === note);
  if (message) return t(message);

  const aborted = /^Partida abortada\/sin avance real detectada por CV \(max_dep=(\d+), first_move_sec=(None|\d+)\)\.$/.exec(note);
  return aborted ? t('Partida abortada/sin avance real detectada por CV (max_dep={depth}, first_move_sec={seconds}).', {
    depth: aborted[1],
    seconds: aborted[2] === 'None' ? '—' : aborted[2],
  }) : note;
}
