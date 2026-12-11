import { useLanguage } from '../i18n/LanguageProvider';
import { AlertTriangle, BarChart3, ShieldCheck } from 'lucide-react';
import type { CatalogStats, CoverageSummary, MatchStatus, TimestampStatus } from '../types';
import { MATCH_STATUS_META, TS_STATUS_META } from '../utils/chessHelpers';

interface StatsTabProps {
  stats: CatalogStats;
  coverage: CoverageSummary;
  generatedAt: string;
}

function BarList({
  title,
  items,
}: {
  title: string;
  items: { label: string; sub?: string; count: number }[];
}) {
  const max = Math.max(1, ...items.map((i) => i.count));
  return (
    <div className="panel">
      <h3>{title}</h3>
      <div className="bar-list">
        {items.map((it) => (
          <div key={it.label} className="bar-row">
            <div className="bar-label">
              <span>{it.label}</span>
              {it.sub && it.sub !== it.label && <small className="muted-sm"> ({it.sub})</small>}
            </div>
            <div className="bar-track">
              <div className="bar-fill" style={{ width: `${Math.round((it.count / max) * 100)}%` }} />
            </div>
            <span className="bar-val">{it.count}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function StatsTab({ stats, coverage, generatedAt }: StatsTabProps) {
  const { t, language, localized } = useLanguage();
  const familyEnglish = new Map(stats.families_catalog.map((family) => [family.family_es, family.family_en]));
  return (
    <section className="stats-section">
      <div className="panel disclaimer-box">
        <AlertTriangle size={18} />
        <div>
          <strong>{t('Nota metodológica sobre el porcentaje de victorias:')}</strong>{' ' + t('Hikaru Nakamura es un Gran Maestro de élite mundial enfrentándose a rivales de entre 500 y 2300 ELO. Su tasa de victorias no debe interpretarse como una medida de eficacia objetiva de una apertura para jugadores aficionados; el valor de este índice es estudiar las ideas, planes y castigos típicos por nivel.')}
        </div>
      </div>

      <div className="panel coverage-panel">
        <div className="panel-title-row">
          <h2><ShieldCheck size={18} />{' ' + t('Cobertura y estado real de verificación')}</h2>
          <span className="muted-sm">{t('Exportado:') + ' '}{generatedAt.slice(0, 19).replace('T', ' ')} UTC</span>
        </div>

        <div className="kpi-grid">
          <div className="kpi-card">
            <div className="kpi-val">{coverage.episodes_audited} / {coverage.episodes_total}</div>
            <div className="kpi-label">{t('Episodios inventariados y auditados')}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-val">{coverage.appearances_played_matched} / {coverage.appearances_played}</div>
            <div className="kpi-label">{t('Partidas jugadas emparejadas con Chess.com')}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-val">{coverage.appearances_by_match_status.verified ?? 0}</div>
            <div className="kpi-label">{t('Partidas confirmadas manualmente')}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-val">{coverage.epd_positions_indexed.toLocaleString(language)}</div>
            <div className="kpi-label">{t('Posiciones EPD indexadas')}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-val">{coverage.games_unused_excluded_from_catalog}</div>
            <div className="kpi-label">{t('Partidas de ch355isgrt fuera de vídeo (excluidas)')}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-val">{coverage.open_issues_count}</div>
            <div className="kpi-label">{t('Incidencias abiertas en auditoría')}</div>
          </div>
        </div>

        <div className="status-breakdown-grid">
          <div>
            <h3>{t('Identidad de la partida')}</h3>
            <ul className="clean-list">
              {Object.entries(coverage.appearances_by_match_status).map(([k, v]) => {
                const meta = MATCH_STATUS_META[k as MatchStatus];
                return <li key={k}>{meta ? t(meta.label) : k} · <b>{v}</b></li>;
              })}
            </ul>
          </div>
          <div>
            <h3>{t('Minuto del vídeo')}</h3>
            <ul className="clean-list">
              {Object.entries(coverage.appearances_by_timestamp_status).map(([k, v]) => {
                const meta = TS_STATUS_META[k as TimestampStatus];
                return <li key={k}>{meta ? t(meta.label) : k} · <b>{v}</b></li>;
              })}
            </ul>
          </div>
          <div>
            <h3>{t('Tipo de aparición')}</h3>
            <ul className="clean-list">
              <li>{t('Jugadas por Hikaru:') + ' '}<b>{coverage.appearances_played}</b></li>
              <li>{t('Ejemplos de terceros:') + ' '}<b>{coverage.appearances_third_party}</b></li>
              <li>{t('Abortadas:') + ' '}<b>{coverage.appearances_aborted}</b></li>
              <li>{t('Hipotéticas independientes:') + ' '}<b>{coverage.appearances_hypothetical}</b></li>
            </ul>
          </div>
        </div>
      </div>

      <div className="stats-grid-2">
        <BarList
          title={t('Aperturas más jugadas por Hikaru con blancas')}
          items={stats.top_hikaru_white_openings.map((x) => ({
            label: localized(x.family_es, x.family_en),
            sub: language === 'es' ? x.family_en : undefined,
            count: x.count,
          }))}
        />
        <BarList
          title={t('Defensas más jugadas por Hikaru con negras')}
          items={stats.top_hikaru_black_defenses.map((x) => ({
            label: localized(x.family_es, x.family_en),
            sub: language === 'es' ? x.family_en : undefined,
            count: x.count,
          }))}
        />
        <BarList
          title={t('Aperturas/defensas contra las que se enfrenta Hikaru')}
          items={stats.top_opponent_openings_faced.map((x) => ({
            label: localized(x.family_es, x.family_en),
            sub: language === 'es' ? x.family_en : undefined,
            count: x.count,
          }))}
        />
        <BarList
          title={t('Distribución por rango de ELO del rival')}
          items={stats.elo_distribution.map((x) => ({
            label: x.bucket,
            count: x.count,
          }))}
        />
      </div>

      <div className="panel">
        <h3><BarChart3 size={16} />{' ' + t('Evolución del repertorio a lo largo de la serie')}</h3>
        <div className="evolution-grid">
          {stats.evolution_by_band.map((b) => (
            <div key={b.band} className="evolution-card">
              <h4>{b.band}</h4>
              <ol className="clean-ol">
                {b.top_families.map((tf) => (
                  <li key={tf.family_es}>
                    <span>{localized(tf.family_es, familyEnglish.get(tf.family_es))}</span>
                    <b>{tf.count}</b>
                  </li>
                ))}
              </ol>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
