import { useMemo, useState } from 'react';
import { Database, Download, Filter, X } from 'lucide-react';
import type { Appearance, CoverageSummary, Episode, FamilyCatalogItem } from '../types';
import {
  exportAppearancesCsv,
  exportAppearancesJson,
  exportAppearancesPgn,
  exportCollectionPgn,
  MATCH_STATUS_META,
  OPENING_ROLE_LABELS,
  TS_STATUS_META,
} from '../utils/chessHelpers';
import { GameResults } from './GameResults';

interface SearchTabProps {
  appearances: Appearance[];
  episodes: Episode[];
  familiesCatalog: FamilyCatalogItem[];
  coverage: Pick<CoverageSummary, 'games_total_chesscom' | 'games_unused_excluded_from_catalog'>;
  onOpenBoard: (item: Appearance) => void;
}

const ELO_PRESETS: { label: string; min: string; max: string }[] = [
  { label: 'Todos', min: '', max: '' },
  { label: '< 800', min: '', max: '799' },
  { label: '600–1000 (Iniciación/Intermedio)', min: '600', max: '1000' },
  { label: '1000–1400', min: '1000', max: '1400' },
  { label: '1400–1800', min: '1400', max: '1800' },
  { label: '1800+', min: '1800', max: '' },
];

export function SearchTab({
  appearances,
  episodes,
  familiesCatalog,
  coverage,
  onOpenBoard,
}: SearchTabProps) {
  const [query, setQuery] = useState('');
  const [startFiltersOpen] = useState(() => !window.matchMedia('(max-width: 820px)').matches);
  const [selectedFamilies, setSelectedFamilies] = useState<string[]>([]);
  const [familyPicker, setFamilyPicker] = useState('');
  const [variantQuery, setVariantQuery] = useState('');
  const [ecoFilter, setEcoFilter] = useState('');
  const [color, setColor] = useState('');
  const [role, setRole] = useState('');
  const [minOppElo, setMinOppElo] = useState('');
  const [maxOppElo, setMaxOppElo] = useState('');
  const [minHikaruElo, setMinHikaruElo] = useState('');
  const [maxHikaruElo, setMaxHikaruElo] = useState('');
  const [episodeFilter, setEpisodeFilter] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [outcome, setOutcome] = useState('');
  const [timeControl, setTimeControl] = useState('');
  const [matchStatus, setMatchStatus] = useState('');
  const [timestampStatus, setTimestampStatus] = useState('');
  const [includeSpecial, setIncludeSpecial] = useState(false);
  const [exportingPgn, setExportingPgn] = useState(false);
  const [pgnError, setPgnError] = useState(false);

  const timeControls = useMemo(
    () => Array.from(new Set(appearances.map((a) => a.time_control).filter(Boolean) as string[])).sort(),
    [appearances]
  );

  async function downloadCollection() {
    setPgnError(false);
    setExportingPgn(true);
    try {
      await exportCollectionPgn(appearances);
    } catch {
      setPgnError(true);
    } finally {
      setExportingPgn(false);
    }
  }

  function addFamily(famEn: string) {
    if (!famEn || selectedFamilies.includes(famEn)) return;
    setSelectedFamilies((prev) => [...prev, famEn]);
    setFamilyPicker('');
  }

  function removeFamily(famEn: string) {
    setSelectedFamilies((prev) => prev.filter((f) => f !== famEn));
  }

  function clearFilters() {
    setQuery('');
    setSelectedFamilies([]);
    setVariantQuery('');
    setEcoFilter('');
    setColor('');
    setRole('');
    setMinOppElo('');
    setMaxOppElo('');
    setMinHikaruElo('');
    setMaxHikaruElo('');
    setEpisodeFilter('');
    setDateFrom('');
    setDateTo('');
    setOutcome('');
    setTimeControl('');
    setMatchStatus('');
    setTimestampStatus('');
    setIncludeSpecial(false);
  }

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    const vq = variantQuery.trim().toLowerCase();
    const eco = ecoFilter.trim().toUpperCase();
    const minOpp = minOppElo ? parseInt(minOppElo, 10) : null;
    const maxOpp = maxOppElo ? parseInt(maxOppElo, 10) : null;
    const minHik = minHikaruElo ? parseInt(minHikaruElo, 10) : null;
    const maxHik = maxHikaruElo ? parseInt(maxHikaruElo, 10) : null;

    return appearances.filter((a) => {
      if (!includeSpecial && a.appearance_type !== 'played') return false;
      if (selectedFamilies.length > 0 && (!a.family_en || !selectedFamilies.includes(a.family_en))) {
        return false;
      }
      if (vq) {
        const vHay = `${a.variant_es || ''} ${a.variant_en || ''} ${a.subvariant_es || ''} ${a.subvariant_en || ''}`.toLowerCase();
        if (!vHay.includes(vq)) return false;
      }
      if (eco && !(a.eco || '').toUpperCase().startsWith(eco)) return false;
      if (color && a.hikaru_color !== color) return false;
      if (role && a.opening_role !== role) return false;
      if (minOpp !== null && (a.opponent_elo === null || a.opponent_elo < minOpp)) return false;
      if (maxOpp !== null && (a.opponent_elo === null || a.opponent_elo > maxOpp)) return false;
      if (minHik !== null && (a.hikaru_elo === null || a.hikaru_elo < minHik)) return false;
      if (maxHik !== null && (a.hikaru_elo === null || a.hikaru_elo > maxHik)) return false;
      if (episodeFilter && a.video_id !== episodeFilter) return false;
      const dt = (a.episode_published_at || a.played_at || '').slice(0, 10);
      if (dateFrom && dt && dt < dateFrom) return false;
      if (dateTo && dt && dt > dateTo) return false;
      if (outcome && a.hikaru_outcome !== outcome) return false;
      if (timeControl && a.time_control !== timeControl) return false;
      if (matchStatus && a.match_status !== matchStatus) return false;
      if (timestampStatus && a.timestamp_status !== timestampStatus) return false;
      if (q) {
        const hay = [
          a.full_name_es,
          a.full_name_en,
          a.eco,
          a.episode_label,
          a.episode_title,
          a.opponent_username,
          a.moves_san,
        ]
          .filter(Boolean)
          .join(' ')
          .toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [
    appearances,
    includeSpecial,
    selectedFamilies,
    variantQuery,
    ecoFilter,
    color,
    role,
    minOppElo,
    maxOppElo,
    minHikaruElo,
    maxHikaruElo,
    episodeFilter,
    dateFrom,
    dateTo,
    outcome,
    timeControl,
    matchStatus,
    timestampStatus,
    query,
  ]);

  return (
    <section className="search-section">
      <div className="panel filters-panel">
        <div className="panel-title-row">
          <h2><Filter size={17} /> Buscador avanzado de partidas</h2>
          <button type="button" className="btn btn-ghost btn-xs" onClick={clearFilters}>
            Limpiar filtros
          </button>
        </div>

          <div className="field search-quick">
            <label htmlFor="search-query">Búsqueda rápida (apertura, ECO, jugada, episodio)</label>
            <input
              id="search-query" value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ej. Caro-Kann, Vienna, B12, #23..."
            />
          </div>

        <details className="search-filters" open={startFiltersOpen}>
          <summary>Filtros de búsqueda</summary>
          <div className="elo-presets-row">
            <span className="meta-k">Acceso rápido ELO rival:</span>
            {ELO_PRESETS.map((p) => {
              const active = minOppElo === p.min && maxOppElo === p.max;
              return (
                <button
                  key={p.label}
                  type="button"
                  className={`chip-btn ${active ? 'active' : ''}`}
                  onClick={() => {
                    setMinOppElo(p.min);
                    setMaxOppElo(p.max);
                  }}
                >
                  {p.label}
                </button>
              );
            })}
          </div>

          <div className="filters-grid">
            <div className="field">
              <label htmlFor="search-familyPicker">Añadir familias de aperturas (multiselección)</label>
              <select id="search-familyPicker" value={familyPicker} onChange={(e) => addFamily(e.target.value)}>
                <option value="">+ Seleccionar apertura/familia...</option>
                {familiesCatalog.map((f) => (
                  <option key={f.family_en} value={f.family_en}>
                    {f.family_es} ({f.family_en}) — {f.count}
                  </option>
                ))}
              </select>
            </div>

            <div className="field">
              <label htmlFor="search-variantQuery">Variante / Subvariante</label>
              <input
                id="search-variantQuery" value={variantQuery}
                onChange={(e) => setVariantQuery(e.target.value)}
                placeholder="Ej. Avance, Dragón, Mieses..."
              />
            </div>

            <div className="field">
              <label htmlFor="search-ecoFilter">Código ECO</label>
              <input
                id="search-ecoFilter" value={ecoFilter}
                onChange={(e) => setEcoFilter(e.target.value)}
                placeholder="Ej. B12, C26, D00"
              />
            </div>

            <div className="field">
              <label htmlFor="search-color">Color de Hikaru</label>
              <select id="search-color" value={color} onChange={(e) => setColor(e.target.value)}>
                <option value="">Ambos colores</option>
                <option value="white">Blancas</option>
                <option value="black">Negras</option>
              </select>
            </div>

            <div className="field">
              <label htmlFor="search-role">Rol en la apertura</label>
              <select id="search-role" value={role} onChange={(e) => setRole(e.target.value)}>
                <option value="">Cualquier rol</option>
                <option value="hikaru_plays">{OPENING_ROLE_LABELS.hikaru_plays}</option>
                <option value="hikaru_faces">{OPENING_ROLE_LABELS.hikaru_faces}</option>
                <option value="mutual">{OPENING_ROLE_LABELS.mutual}</option>
              </select>
            </div>

            <div className="field">
              <span className="meta-k" id="search-minOppElo">ELO rival (mín / máx)</span>
              <div className="dual-input" role="group" aria-labelledby="search-minOppElo">
                <input type="number" aria-label="ELO mínimo del rival" value={minOppElo} onChange={(e) => setMinOppElo(e.target.value)} placeholder="Mín" />
                <input type="number" aria-label="ELO máximo del rival" value={maxOppElo} onChange={(e) => setMaxOppElo(e.target.value)} placeholder="Máx" />
              </div>
            </div>

            <div className="field">
              <span className="meta-k" id="search-minHikaruElo">ELO Hikaru (mín / máx)</span>
              <div className="dual-input" role="group" aria-labelledby="search-minHikaruElo">
                <input type="number" aria-label="ELO mínimo de Hikaru" value={minHikaruElo} onChange={(e) => setMinHikaruElo(e.target.value)} placeholder="Mín" />
                <input type="number" aria-label="ELO máximo de Hikaru" value={maxHikaruElo} onChange={(e) => setMaxHikaruElo(e.target.value)} placeholder="Máx" />
              </div>
            </div>

            <div className="field">
              <label htmlFor="search-episodeFilter">Episodio</label>
              <select id="search-episodeFilter" value={episodeFilter} onChange={(e) => setEpisodeFilter(e.target.value)}>
                <option value="">Todos los episodios ({episodes.length})</option>
                {episodes.map((e) => (
                  <option key={e.video_id} value={e.video_id}>
                    {e.episode_label || '?'} — {e.title.slice(0, 48)}
                  </option>
                ))}
              </select>
            </div>

            <div className="field">
              <span className="meta-k" id="search-dateFrom">Fecha publicación (desde / hasta)</span>
              <div className="dual-input" role="group" aria-labelledby="search-dateFrom">
                <input type="date" aria-label="Fecha de publicación desde" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
                <input type="date" aria-label="Fecha de publicación hasta" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
              </div>
            </div>

            <div className="field">
              <label htmlFor="search-outcome">Resultado</label>
              <select id="search-outcome" value={outcome} onChange={(e) => setOutcome(e.target.value)}>
                <option value="">Todos</option>
                <option value="win">Victoria de Hikaru</option>
                <option value="loss">Derrota de Hikaru</option>
                <option value="draw">Tablas</option>
              </select>
            </div>

            <div className="field">
              <label htmlFor="search-timeControl">Control de tiempo</label>
              <select id="search-timeControl" value={timeControl} onChange={(e) => setTimeControl(e.target.value)}>
                <option value="">Todos</option>
                {timeControls.map((tc) => (
                  <option key={tc} value={tc}>
                    {tc === '600' ? '10+0 Rápidas (600s)' : tc}
                  </option>
                ))}
              </select>
            </div>

            <div className="field">
              <label htmlFor="search-matchStatus">Identidad de la partida</label>
              <select id="search-matchStatus" value={matchStatus} onChange={(e) => setMatchStatus(e.target.value)}>
                <option value="">Cualquier estado</option>
                {Object.entries(MATCH_STATUS_META).map(([value, { label }]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
            </div>

            <div className="field">
              <label htmlFor="search-timestampStatus">Minuto del vídeo</label>
              <select id="search-timestampStatus" value={timestampStatus} onChange={(e) => setTimestampStatus(e.target.value)}>
                <option value="">Cualquier estado</option>
                {Object.entries(TS_STATUS_META).map(([value, { label }]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
            </div>
          </div>

          {selectedFamilies.length > 0 && (
            <div className="selected-chips">
              {selectedFamilies.map((f) => {
                const meta = familiesCatalog.find((x) => x.family_en === f);
                return (
                  <span key={f} className="active-chip">
                    {meta ? meta.family_es : f}
                    <button type="button" onClick={() => removeFamily(f)} aria-label={`Quitar ${f}`}>
                      <X size={13} />
                    </button>
                  </span>
                );
              })}
            </div>
          )}

          <div className="filters-footer">
            <label className="checkbox-label">
              <input
                type="checkbox"
                checked={includeSpecial}
                onChange={(e) => setIncludeSpecial(e.target.checked)}
              />
              Mostrar también ejemplos de terceros (Ep. #7 Phil Gordon), hipotéticas y abortadas
            </label>
          </div>
        </details>
      </div>

      <div className="results-toolbar">
        <div>
          <strong>{filtered.length}</strong> {filtered.length === 1 ? 'resultado' : 'resultados'}
        </div>
        <div className="export-buttons">
          <span className="meta-k">Exportar búsqueda:</span>
          <button type="button" className="btn btn-ghost btn-xs" onClick={() => exportAppearancesCsv(filtered)}>
            <Download size={13} /> CSV
          </button>
          <button type="button" className="btn btn-ghost btn-xs" onClick={() => exportAppearancesJson(filtered)}>
            <Download size={13} /> JSON
          </button>
          <button type="button" className="btn btn-ghost btn-xs" onClick={() => exportAppearancesPgn(filtered)}>
            <Download size={13} /> PGN
          </button>
          <span className="divider">|</span>
          <span className="meta-k">Colección completa:</span>
          <a className="btn btn-ghost btn-xs" href="./data/slowkaru_all.csv" download>CSV</a>
          <a className="btn btn-ghost btn-xs" href="./data/slowkaru_all.json" download>JSON</a>
          <button type="button" className="btn btn-ghost btn-xs" aria-label="Descargar colección PGN" disabled={exportingPgn} onClick={downloadCollection}>
            {exportingPgn ? 'Preparando PGN…' : 'PGN'}
          </button>
          <a className="btn btn-ghost btn-xs" href="./data/slowkaru.db" download>
            <Database size={13} /> SQLite (base de auditoría)
          </a>
        </div>
      </div>

      <p className="muted-sm download-note">
        La base SQLite contiene {coverage.games_total_chesscom} partidas de Chess.com,
        incluidas {coverage.games_unused_excluded_from_catalog} fuera del catálogo.
      </p>

      {pgnError && <p className="error-inline" role="alert">No se pudo descargar la colección PGN. Vuelve a intentarlo.</p>}

      {filtered.length === 0 ? (
        <div className="empty-box">
          No hay partidas que coincidan con estos filtros. Prueba a ampliar el rango de ELO o limpiar los filtros.
        </div>
      ) : (
        <GameResults items={filtered} onOpenBoard={onOpenBoard} layout="cards-grid" />
      )}
    </section>
  );
}
