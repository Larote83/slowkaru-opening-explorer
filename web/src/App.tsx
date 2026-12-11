import { useEffect, useMemo, useState } from 'react';
import { BarChart3, Bookmark, Compass, Film, Search } from 'lucide-react';
import type { Appearance, CatalogData, EpdIndex } from './types';
import { OpeningExplorerTab } from './components/OpeningExplorerTab';
import { SearchTab } from './components/SearchTab';
import { RepertoireTab } from './components/RepertoireTab';
import { EpisodesTab } from './components/EpisodesTab';
import { StatsTab } from './components/StatsTab';
import { PgnModal } from './components/PgnModal';

type TabKey = 'explorer' | 'search' | 'repertoire' | 'episodes' | 'stats';

export function App() {
  const [tab, setTab] = useState<TabKey>('explorer');
  const [catalog, setCatalog] = useState<CatalogData | null>(null);
  const [epdIndex, setEpdIndex] = useState<EpdIndex | null>(null);
  const [error, setError] = useState<string>('');
  const [modalItem, setModalItem] = useState<Appearance | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const [catRes, epdRes] = await Promise.all([
          fetch('./data/catalog.json'),
          fetch('./data/epd_index.json'),
        ]);
        if (!catRes.ok || !epdRes.ok) {
          throw new Error(`Error cargando datos estáticos (${catRes.status}/${epdRes.status})`);
        }
        const [catJson, epdJson] = await Promise.all([catRes.json(), epdRes.json()]);
        if (!cancelled) {
          setCatalog(catJson);
          setEpdIndex(epdJson);
        }
      } catch (e) {
        if (!cancelled) {
          setError(e instanceof Error ? e.message : 'No se pudieron cargar los datos.');
        }
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, []);

  const appearancesById = useMemo(() => {
    const map = new Map<number, Appearance>();
    if (catalog) {
      for (const a of catalog.appearances) {
        map.set(a.appearance_id, a);
      }
    }
    return map;
  }, [catalog]);

  return (
    <div className="app-shell">
      <header className="top-header">
        <div className="brand-row">
          <div>
            <h1>Master Slowkaru Opening Explorer</h1>
            <p className="subtitle">
              Índice interactivo de aperturas, posiciones y marcas temporales de la serie educativa del GM Hikaru Nakamura
            </p>
          </div>
          {catalog && (
            <div className="header-pills">
              <span className="badge badge-info">{catalog.coverage.episodes_total} episodios</span>
              <span className="badge badge-info">
                {catalog.coverage.appearances_played_matched} partidas emparejadas
              </span>
              <span className="badge badge-muted">
                {catalog.coverage.epd_positions_indexed.toLocaleString('es-ES')} posiciones EPD
              </span>
            </div>
          )}
        </div>

        <nav className="main-nav" aria-label="Navegación principal">
          <button
            type="button"
            className={`nav-btn ${tab === 'explorer' ? 'active' : ''}`}
            aria-current={tab === 'explorer' ? 'page' : undefined}
            onClick={() => setTab('explorer')}
          >
            <Compass size={16} /> Explorador de tablero
          </button>
          <button
            type="button"
            className={`nav-btn ${tab === 'search' ? 'active' : ''}`}
            aria-current={tab === 'search' ? 'page' : undefined}
            onClick={() => setTab('search')}
          >
            <Search size={16} /> Buscador avanzado
          </button>
          <button
            type="button"
            className={`nav-btn ${tab === 'repertoire' ? 'active' : ''}`}
            aria-current={tab === 'repertoire' ? 'page' : undefined}
            onClick={() => setTab('repertoire')}
          >
            <Bookmark size={16} /> Mi repertorio
          </button>
          <button
            type="button"
            className={`nav-btn ${tab === 'episodes' ? 'active' : ''}`}
            aria-current={tab === 'episodes' ? 'page' : undefined}
            onClick={() => setTab('episodes')}
          >
            <Film size={16} /> Episodios
          </button>
          <button
            type="button"
            className={`nav-btn ${tab === 'stats' ? 'active' : ''}`}
            aria-current={tab === 'stats' ? 'page' : undefined}
            onClick={() => setTab('stats')}
          >
            <BarChart3 size={16} /> Estadísticas y cobertura
          </button>
        </nav>
      </header>

      <main className="main-content">
        {error && <div className="error-box">{error}</div>}
        {!error && (!catalog || !epdIndex) && (
          <div className="loading-box">Cargando catálogo de Slowkaru e índice de posiciones EPD...</div>
        )}

        {catalog && epdIndex && (
          <>
            {tab === 'explorer' && (
              <OpeningExplorerTab
                appearancesById={appearancesById}
                epdIndex={epdIndex}
                onOpenBoard={setModalItem}
              />
            )}
            {tab === 'search' && (
              <SearchTab
                appearances={catalog.appearances}
                episodes={catalog.episodes}
                familiesCatalog={catalog.stats.families_catalog}
                onOpenBoard={setModalItem}
              />
            )}
            {tab === 'repertoire' && (
              <RepertoireTab
                appearances={catalog.appearances}
                familiesCatalog={catalog.stats.families_catalog}
                onOpenBoard={setModalItem}
              />
            )}
            {tab === 'episodes' && (
              <EpisodesTab
                episodes={catalog.episodes}
                appearances={catalog.appearances}
                onOpenBoard={setModalItem}
              />
            )}
            {tab === 'stats' && (
              <StatsTab
                stats={catalog.stats}
                coverage={catalog.coverage}
                generatedAt={catalog.generated_at}
              />
            )}
          </>
        )}
      </main>

      <footer className="site-footer">
        <div>
          Fuentes: Playlist oficial de <strong>@GMHikaru</strong> (YouTube), API pública de <strong>Chess.com</strong> (<code>ch355isgrt</code>) y taxonomía <strong>lichess-org/chess-openings</strong> (CC0).
        </div>
        <div>
          Proyecto educativo personal — los estados de verificación reflejan fielmente el grado real de auditoría en SQLite.
        </div>
      </footer>

      <PgnModal item={modalItem} onClose={() => setModalItem(null)} />
    </div>
  );
}

export default App;
