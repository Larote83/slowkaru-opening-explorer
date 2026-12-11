import { formatRepertoireLine, presetLabels, repertoireLineLabel } from '../i18n/catalogText';
import { useLanguage } from '../i18n/LanguageProvider';
import { useEffect, useRef, useState } from 'react';
import { Bookmark, Plus, RotateCcw, Trash2 } from 'lucide-react';
import type { Appearance, FamilyCatalogItem, RepertoireItem } from '../types';
import { GameCard } from './GameCard';
import { RepertoireReview } from './RepertoireReview';
import { repertoireMatches } from '../utils/repertoire';

interface RepertoireTabProps {
  appearances: Appearance[];
  familiesCatalog: FamilyCatalogItem[];
  onOpenBoard: (item: Appearance) => void;
}

const STORAGE_KEY = 'slowkaru_personal_repertoire_v1';

const DEFAULT_PRESET: RepertoireItem[] = [
  {
    id: 'preset-ruy-lopez',
    label: presetLabels['preset-ruy-lopez'],
    family_en: 'Ruy Lopez',
    family_es: 'Apertura Española (Ruy López)',
    hikaru_color: 'white',
    min_opp_elo: 600,
    max_opp_elo: 1000,
    notes: 'Preset opcional principiante/intermedio (~750 Chess.com)',
  },
  {
    id: 'preset-vienna',
    label: presetLabels['preset-vienna'],
    family_en: 'Vienna Game',
    family_es: 'Apertura Vienesa',
    hikaru_color: 'white',
    min_opp_elo: 600,
    max_opp_elo: 1000,
    notes: 'Ideal contra 1...e5 a nivel iniciación/intermedio',
  },
  {
    id: 'preset-caro-kann',
    label: presetLabels['preset-caro-kann'],
    family_en: 'Caro-Kann Defense',
    family_es: 'Defensa Caro-Kann',
    hikaru_color: 'black',
    min_opp_elo: 600,
    max_opp_elo: 1000,
    notes: 'Estructura sólida contra 1.e4',
  },
  {
    id: 'preset-kid',
    label: presetLabels['preset-kid'],
    family_en: "King's Indian Defense",
    family_es: 'Defensa India de Rey',
    hikaru_color: 'black',
    min_opp_elo: 600,
    max_opp_elo: 1000,
    notes: 'Esquema temático con negras frente a 1.d4',
  },
];

export function RepertoireTab({
  appearances,
  familiesCatalog,
  onOpenBoard,
}: RepertoireTabProps) {
  const { t, language, localized } = useLanguage();
  const [items, setItems] = useState<RepertoireItem[]>(() => {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (Array.isArray(parsed)) return parsed;
      }
    } catch {
      // ignore storage errors
    }
    return DEFAULT_PRESET;
  });

  const [selectedId, setSelectedId] = useState<string>(items[0]?.id || '');
  const [ignoreEloLimit, setIgnoreEloLimit] = useState<boolean>(false);
  const [reviewing, setReviewing] = useState(false);
  const reviewButtonRef = useRef<HTMLButtonElement>(null);
  const restoreFocus = useRef(false);

  useEffect(() => {
    if (!reviewing && restoreFocus.current) {
      reviewButtonRef.current?.focus();
      restoreFocus.current = false;
    }
  }, [reviewing]);

  // Add new repertoire line form
  const [newFam, setNewFam] = useState<string>('Scotch Game');
  const [newColor, setNewColor] = useState<'white' | 'black'>('white');
  const [newMinElo, setNewMinElo] = useState<string>('600');
  const [newMaxElo, setNewMaxElo] = useState<string>('1000');

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(items));
    } catch {
      // ignore storage errors
    }
  }, [items]);

  if (reviewing) {
    return <RepertoireReview appearances={appearances} items={items} onExit={() => setReviewing(false)} />;
  }

  function matchForLine(line: RepertoireItem, relaxElo: boolean): Appearance[] {
    return repertoireMatches(appearances, [line], relaxElo);
  }

  function addLine() {
    const meta = familiesCatalog.find((f) => f.family_en === newFam);
    const minE = newMinElo ? parseInt(newMinElo, 10) : null;
    const maxE = newMaxElo ? parseInt(newMaxElo, 10) : null;
    const item: RepertoireItem = {
      id: `custom-${Date.now()}`,
      label: formatRepertoireLine(meta?.family_es ?? newFam, newColor === 'white' ? 'Blancas' : 'Negras', minE, maxE),
      family_en: newFam,
      family_es: meta ? meta.family_es : newFam,
      hikaru_color: newColor,
      min_opp_elo: minE,
      max_opp_elo: maxE,
    };
    setItems((prev) => [...prev, item]);
    setSelectedId(item.id);
  }

  function removeLine(id: string) {
    setItems((prev) => {
      const next = prev.filter((x) => x.id !== id);
      if (selectedId === id) setSelectedId(next[0]?.id || '');
      return next;
    });
  }

  function resetPreset() {
    setItems(DEFAULT_PRESET);
    setSelectedId(DEFAULT_PRESET[0].id);
  }

  const activeLine = items.find((x) => x.id === selectedId) || items[0] || null;
  const activeFamily = localized(activeLine?.family_es, activeLine?.family_en);
  const activeMatches = activeLine ? matchForLine(activeLine, ignoreEloLimit) : [];
  const allEloMatches = activeLine ? matchForLine(activeLine, true) : [];

  return (
    <section className="repertoire-layout">
      <div className="panel">
        <div className="panel-title-row">
          <h2><Bookmark size={17} />{' ' + t('Mi repertorio personal')}</h2>
          <div className="rep-heading-actions">
            {items.length > 0 && (
              <button
                type="button"
                ref={reviewButtonRef}
                className="btn btn-secondary rep-review-button"
                onClick={() => {
                  restoreFocus.current = true;
                  setReviewing(true);
                }}
              >
                {t('Repasar con tarjetas')}
              </button>
            )}
            <button type="button" className="btn btn-ghost btn-xs" onClick={resetPreset}>
              <RotateCcw size={13} />{' ' + t('Restaurar preset 600–1000')}
            </button>
          </div>
        </div>
        <p className="muted-sm">
          {t('Guardado automáticamente en tu navegador. Usa tu repertorio para acceder rápidamente a las aperturas que estudias.')}
        </p>

        <div className="rep-list">
          {items.map((line) => {
            const countStrict = matchForLine(line, false).length;
            const countAll = matchForLine(line, true).length;
            const label = repertoireLineLabel(line, language, t);
            const white = line.hikaru_color === 'white';
            return (
              <div
                key={line.id}
                className={`rep-item ${activeLine?.id === line.id ? 'active' : ''}`}
              >
                <button type="button" className="rep-item-main" aria-pressed={activeLine?.id === line.id} onClick={() => setSelectedId(line.id)}>
                  <strong>{label}</strong>
                  <span className="muted-sm">
                    {white ? '♔' : '♚'} {t(white ? 'Blancas' : 'Negras')} ·{' '}
                    {t('{count} en rango ELO ({total} en toda la serie)', { count: countStrict, total: countAll })}
                  </span>
                </button>
                <button
                  type="button"
                  className="icon-btn"
                  onClick={() => removeLine(line.id)}
                  aria-label={t('Eliminar {line}', { line: label })}
                >
                  <Trash2 size={14} />
                </button>
              </div>
            );
          })}
        </div>

        <div className="rep-add-box">
          <h3>{t('Añadir apertura al repertorio')}</h3>
          <div className="rep-add-grid">
            <select aria-label={t('Familia de apertura')} value={newFam} onChange={(e) => setNewFam(e.target.value)}>
              {familiesCatalog.map((f) => (
                <option key={f.family_en} value={f.family_en}>
                  {localized(f.family_es, f.family_en)} ({f.count})
                </option>
              ))}
            </select>
            <select aria-label={t('Color de Hikaru')} value={newColor} onChange={(e) => setNewColor(e.target.value as 'white' | 'black')}>
              <option value="white">{t('Hikaru con blancas')}</option>
              <option value="black">{t('Hikaru con negras')}</option>
            </select>
            <input type="number" aria-label={t('ELO mínimo del rival')} value={newMinElo} onChange={(e) => setNewMinElo(e.target.value)} placeholder={t('ELO mín')} />
            <input type="number" aria-label={t('ELO máximo del rival')} value={newMaxElo} onChange={(e) => setNewMaxElo(e.target.value)} placeholder={t('ELO máx')} />
            <button type="button" className="btn btn-primary" onClick={addLine}>
              <Plus size={14} />{' ' + t('Añadir')}
            </button>
          </div>
        </div>
      </div>

      <div className="panel">
        {activeLine ? (
          <>
            <div className="panel-title-row">
              <div>
                <h2>{repertoireLineLabel(activeLine, language, t)}</h2>
                <div className="muted-sm">
                  {activeFamily}{language === 'es' && activeFamily !== activeLine.family_en ? ` (${activeLine.family_en})` : ''} ·{' '}
                  {activeMatches.length}{' ' + t('partidas mostradas (')}{allEloMatches.length}{' ' + t('en todos los niveles)')}
                </div>
              </div>
              <label className="checkbox-label">
                <input
                  type="checkbox"
                  checked={ignoreEloLimit}
                  onChange={(e) => setIgnoreEloLimit(e.target.checked)}
                />
                {t('Mostrar todos los ELOs (')}{allEloMatches.length})
              </label>
            </div>

            {activeMatches.length === 0 ? (
              <div className="empty-box">
                {t('No hay partidas de {family} con {color} dentro del rango {range} ELO.', {
                  family: activeFamily,
                  color: t(activeLine.hikaru_color === 'white' ? 'blancas' : 'negras'),
                  range: `${activeLine.min_opp_elo ?? 0}–${activeLine.max_opp_elo ?? '∞'}`,
                })}
                {allEloMatches.length > 0 && (
                  <div style={{ marginTop: 10 }}>
                    <button type="button" className="btn btn-secondary" onClick={() => setIgnoreEloLimit(true)}>
                      {t('Ver las {count} partidas de esta apertura en todos los ELOs', { count: allEloMatches.length })}
                    </button>
                  </div>
                )}
              </div>
            ) : (
              <div className="cards-stack">
                {activeMatches.map((a) => (
                  <GameCard key={a.appearance_id} item={a} onOpenBoard={onOpenBoard} />
                ))}
              </div>
            )}
          </>
        ) : (
          <div className="empty-box">{t('Añade una apertura a tu repertorio para comenzar.')}</div>
        )}
      </div>
    </section>
  );
}
