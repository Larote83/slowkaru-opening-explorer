import { useLanguage } from './i18n/LanguageProvider';
import { lazy, Suspense, useEffect, useMemo, useState } from 'react';
import { BarChart3, Bookmark, Compass, Film, Search } from 'lucide-react';
import type { Appearance, CatalogData, EpdIndex } from './types';
import { OpeningExplorerTab } from './components/OpeningExplorerTab';
import { PwaStatus } from './components/PwaStatus';
import { OnlineContext, useOnlineStatus } from './utils/connection';
import { ALL_ELO, eloBands, readMyLevel, storeMyLevel, type EloRange } from './utils/elo';
import { readPositionLink } from './utils/positionLink';

const SearchTab = lazy(() => import('./components/SearchTab').then((module) => ({ default: module.SearchTab })));
const RepertoireTab = lazy(() => import('./components/RepertoireTab').then((module) => ({ default: module.RepertoireTab })));
const EpisodesTab = lazy(() => import('./components/EpisodesTab').then((module) => ({ default: module.EpisodesTab })));
const StatsTab = lazy(() => import('./components/StatsTab').then((module) => ({ default: module.StatsTab })));
const PgnModal = lazy(() => import('./components/PgnModal').then((module) => ({ default: module.PgnModal })));

type LoadError = { file: string; status?: number };

type TabKey = 'explorer' | 'search' | 'repertoire' | 'episodes' | 'stats';

function readLinkedPosition() {
  const fragment = window.location.hash;
  const position = readPositionLink(fragment);
  return position === null ? null : { fragment, position };
}

export default function App() {
  const { language, setLanguage, t } = useLanguage();
  const online = useOnlineStatus();
  const [tab, setTab] = useState<TabKey>('explorer');
  const [linkedPosition, setLinkedPosition] = useState(readLinkedPosition);
  const [catalog, setCatalog] = useState<CatalogData | null>(null);
  const [epdIndex, setEpdIndex] = useState<EpdIndex | null>(null);
  const [catalogError, setCatalogError] = useState<LoadError | null>(null);
  const [epdError, setEpdError] = useState<LoadError | null>(null);
  const [modalItem, setModalItem] = useState<Appearance | null>(null);
  const [rivalEloRange, setRivalEloRange] = useState(ALL_ELO);
  const [myLevel, setMyLevel] = useState(readMyLevel);
  const bands = useMemo(() => eloBands(catalog?.appearances ?? []), [catalog]);

  function saveMyLevel(range: EloRange) {
    setMyLevel(range);
    setRivalEloRange(range);
    return storeMyLevel(range);
  }

  const rivalElo = { range: rivalEloRange, bands, myLevel, onChange: setRivalEloRange, onSaveMyLevel: saveMyLevel };

  useEffect(() => {
    function openLinkedPosition() {
      const next = readLinkedPosition();
      setLinkedPosition(next);
      if (next) {
        setTab('explorer');
        setModalItem(null);
      }
    }

    window.addEventListener('hashchange', openLinkedPosition);
    return () => window.removeEventListener('hashchange', openLinkedPosition);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    async function load<T>(file: string, onSuccess: (value: T) => void, onError: (error: LoadError) => void) {
      try {
        const response = await fetch(`./data/${file}`, { signal: controller.signal });
        if (!response.ok) {
          if (!controller.signal.aborted) onError({ file, status: response.status });
          return;
        }
        const data = await response.json() as T;
        if (!controller.signal.aborted) onSuccess(data);
      } catch {
        if (!controller.signal.aborted) onError({ file });
      }
    }
    void load<CatalogData>('catalog.json', setCatalog, setCatalogError);
    void load<EpdIndex>('epd_index.json', setEpdIndex, setEpdError);
    return () => controller.abort();
  }, []);

  function loadErrorText({ file, status }: LoadError) {
    return status === undefined
      ? t('No se pudo cargar {file}.', { file })
      : t('No se pudo cargar {file} ({status}).', { file, status });
  }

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
    <OnlineContext.Provider value={online}>
      <div className="app-shell">
        <header className="top-header">
          <div className="brand-row">
            <h1>Master Slowkaru Opening Explorer</h1>
            <div className="language-switch" role="group" aria-label={t('Idioma')}>
              <button type="button" className="btn btn-ghost" lang="es" aria-pressed={language === 'es'} onClick={() => setLanguage('es')}>
                Español
              </button>
              <button type="button" className="btn btn-ghost" lang="en" aria-pressed={language === 'en'} onClick={() => setLanguage('en')}>
                English
              </button>
            </div>
            <p className="subtitle">
              {t('Índice interactivo de aperturas, posiciones y marcas temporales de la serie educativa del GM Hikaru Nakamura')}
            </p>
            {catalog && (
              <div className="header-pills">
                <span className="badge badge-info">{catalog.coverage.episodes_total}{' ' + t('episodios')}</span>
                <span className="badge badge-info">
                  {catalog.coverage.appearances_played_matched}{' ' + t('partidas emparejadas')}
                </span>
                <span className="badge badge-muted">
                  {catalog.coverage.epd_positions_indexed.toLocaleString(language)}{' ' + t('posiciones EPD')}
                </span>
              </div>
            )}
          </div>

          <nav className="main-nav" aria-label={t('Navegación principal')}>
            <button
              type="button"
              className={`nav-btn ${tab === 'explorer' ? 'active' : ''}`}
              aria-current={tab === 'explorer' ? 'page' : undefined}
              onClick={() => setTab('explorer')}
            >
              <Compass aria-hidden="true" size={16} />
              <span className="nav-full">{t('Explorador de tablero')}</span>
              <span className="nav-short">{t('Tablero')}</span>
            </button>
            <button
              type="button"
              className={`nav-btn ${tab === 'search' ? 'active' : ''}`}
              aria-current={tab === 'search' ? 'page' : undefined}
              onClick={() => setTab('search')}
            >
              <Search aria-hidden="true" size={16} />
              <span className="nav-full">{t('Buscador avanzado')}</span>
              <span className="nav-short">{t('Buscar')}</span>
            </button>
            <button
              type="button"
              className={`nav-btn ${tab === 'repertoire' ? 'active' : ''}`}
              aria-current={tab === 'repertoire' ? 'page' : undefined}
              onClick={() => setTab('repertoire')}
            >
              <Bookmark aria-hidden="true" size={16} />
              <span className="nav-full">{t('Mi repertorio')}</span>
              <span className="nav-short">{t('Repertorio')}</span>
            </button>
            <button
              type="button"
              className={`nav-btn ${tab === 'episodes' ? 'active' : ''}`}
              aria-current={tab === 'episodes' ? 'page' : undefined}
              onClick={() => setTab('episodes')}
            >
              <Film aria-hidden="true" size={16} /> <span>{t('Episodios')}</span>
            </button>
            <button
              type="button"
              className={`nav-btn ${tab === 'stats' ? 'active' : ''}`}
              aria-current={tab === 'stats' ? 'page' : undefined}
              onClick={() => setTab('stats')}
            >
              <BarChart3 aria-hidden="true" size={16} />
              <span className="nav-full">{t('Estadísticas y cobertura')}</span>
              <span className="nav-short">{t('Estadísticas')}</span>
            </button>
          </nav>
        </header>

        <main className="main-content">
          <PwaStatus />
          {catalogError && <div className="error-box" role="alert">{loadErrorText(catalogError)}</div>}
          {tab === 'explorer' && epdError && <div className="error-box" role="alert">{loadErrorText(epdError)}</div>}
          {!catalogError && !catalog && (
            <div className="loading-box" role="status">{t('Cargando catálogo de Slowkaru…')}</div>
          )}
          {tab === 'explorer' && catalog && !epdIndex && !epdError && (
            <div className="loading-box" role="status">{t('Cargando índice de posiciones…')}</div>
          )}

          {catalog && (
            <Suspense fallback={<div className="loading-box" role="status">{t('Cargando esta sección…')}</div>}>
              {tab === 'explorer' && epdIndex && (
                <OpeningExplorerTab
                  key={linkedPosition?.fragment}
                  linkedPosition={linkedPosition?.position}
                  appearancesById={appearancesById}
                  epdIndex={epdIndex}
                  rivalElo={rivalElo}
                  onOpenBoard={setModalItem}
                />
              )}
              {tab === 'search' && (
                <SearchTab
                  appearances={catalog.appearances}
                  episodes={catalog.episodes}
                  familiesCatalog={catalog.stats.families_catalog}
                  coverage={catalog.coverage}
                  rivalElo={rivalElo}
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
            </Suspense>
          )}
        </main>

        <footer className="site-footer">
          <div>
            {t('Fuentes: Playlist oficial de') + ' '}<strong>@GMHikaru</strong>{' ' + t('(YouTube), API pública de') + ' '}<strong>Chess.com</strong> (<code>ch355isgrt</code>{t(') y taxonomía') + ' '}<strong>lichess-org/chess-openings</strong> (CC0).
          </div>
          <div>
            {t('Los estados de verificación reflejan fielmente el grado real de auditoría en SQLite.')}
          </div>
          <div>{t('Proyecto no oficial hecho por un fan.')}</div>
        </footer>

        {modalItem && (
          <Suspense fallback={<div className="loading-box" role="status">{t('Cargando partida…')}</div>}>
            <PgnModal item={modalItem} onClose={() => setModalItem(null)} />
          </Suspense>
        )}
      </div>
    </OnlineContext.Provider>
  );
}
