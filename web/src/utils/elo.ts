export interface EloRange {
  min: number | null;
  max: number | null;
}

export const ALL_ELO: EloRange = { min: null, max: null };
const BAND_SIZE = 200;
const MY_LEVEL_KEY = 'slowkaru-my-level';

export function eloBands(appearances: readonly { opponent_elo: number | null }[]): EloRange[] {
  const starts = new Set<number>();
  for (const { opponent_elo } of appearances) {
    if (opponent_elo !== null) starts.add(Math.floor(opponent_elo / BAND_SIZE) * BAND_SIZE);
  }
  return [...starts].sort((a, b) => a - b).map((min) => ({ min, max: min + BAND_SIZE - 1 }));
}

export function matchesElo(elo: number | null, { min, max }: EloRange): boolean {
  if (min === null && max === null) return true;
  return elo !== null && (min === null || elo >= min) && (max === null || elo <= max);
}

export function parseEloRange(minInput: string, maxInput: string): EloRange | null {
  const [minText, maxText] = [minInput.trim(), maxInput.trim()];
  if ([minText, maxText].some((text) => text && (!/^\d+$/.test(text) || !Number.isSafeInteger(Number(text))))) {
    return null;
  }
  const min = minText ? Number(minText) : null;
  const max = maxText ? Number(maxText) : null;
  return min !== null && max !== null && min > max ? null : { min, max };
}

export function readMyLevel(): EloRange | null {
  try {
    const parts = localStorage.getItem(MY_LEVEL_KEY)?.split(':');
    if (parts?.length !== 2) return null;
    const saved = parseEloRange(parts[0], parts[1]);
    return saved?.min != null && saved.max !== null ? saved : null;
  } catch {
    return null;
  }
}

export function storeMyLevel(range: EloRange): boolean {
  try {
    localStorage.setItem(MY_LEVEL_KEY, `${range.min}:${range.max}`);
    return true;
  } catch {
    return false;
  }
}
