import type { Message } from '../i18n/messages';
import { useLanguage } from '../i18n/LanguageProvider';
import { useMemo, useState } from 'react';
import { Chess, DEFAULT_POSITION } from 'chess.js';
import type { Key } from '@lichess-org/chessground/types';
import { ChevronLeft, ChevronRight, Copy, RotateCcw, RotateCw } from 'lucide-react';
import type { Appearance, EpdIndex } from '../types';
import { canonicalEpd, filteredContinuations } from '../utils/chessHelpers';
import { ChessgroundBoard } from './ChessgroundBoard';
import { GameResults } from './GameResults';
import { RivalEloFilter, type RivalEloFilterProps } from './RivalEloFilter';
import { matchesElo } from '../utils/elo';
import type { SharedPosition } from '../utils/positionLink';
import { CopyPositionLink } from './CopyPositionLink';
import { TrainingTab } from './TrainingTab';

interface OpeningExplorerTabProps {
  linkedPosition?: SharedPosition | 'invalid';
  appearancesById: Map<number, Appearance>;
  epdIndex: EpdIndex;
  rivalElo: RivalEloFilterProps;
  onOpenBoard: (item: Appearance) => void;
}

const QUICK_LINES = [
  { label: 'Caro-Kann (1.e4 c6)', moves: ['e4', 'c6'] },
  { label: 'Siciliana (1.e4 c5)', moves: ['e4', 'c5'] },
  { label: 'Vienesa (1.e4 e5 2.Nc3)', moves: ['e4', 'e5', 'Nc3'] },
  { label: 'Ruy López (1.e4 e5 2.Nf3 Nc6 3.Bb5)', moves: ['e4', 'e5', 'Nf3', 'Nc6', 'Bb5'] },
  { label: 'Escocesa (1.e4 e5 2.Nf3 Nc6 3.d4)', moves: ['e4', 'e5', 'Nf3', 'Nc6', 'd4'] },
  { label: 'Sistema Londres (1.d4 d5 2.Bf4)', moves: ['d4', 'd5', 'Bf4'] },
  { label: 'India de Rey (1.d4 Nf6 2.c4 g6)', moves: ['d4', 'Nf6', 'c4', 'g6'] },
] as const;

export function OpeningExplorerTab({
  linkedPosition,
  appearancesById,
  epdIndex,
  rivalElo,
  onOpenBoard,
}: OpeningExplorerTabProps) {
  const { t } = useLanguage();
  const initialPosition = linkedPosition === 'invalid' ? undefined : linkedPosition;
  const [baseFen, setBaseFen] = useState(initialPosition?.fen ?? DEFAULT_POSITION);
  const [historySan, setHistorySan] = useState<string[]>([]);
  const [cursor, setCursor] = useState<number>(0);
  const [orientation, setOrientation] = useState<SharedPosition['orientation']>(initialPosition?.orientation ?? 'white');
  const [colorFilter, setColorFilter] = useState<string>('');
  const [seqInput, setSeqInput] = useState<string>('');
  const [fenInput, setFenInput] = useState<string>('');
  const [inputErr, setInputErr] = useState<{ message: Message; move?: string } | null>(null);
  const [copyStatus, setCopyStatus] = useState<{ epd: string; message: Message } | null>(null);
  const [keyboardMove, setKeyboardMove] = useState('');
  const [training, setTraining] = useState(false);

  const { chess, lastMove } = useMemo(() => {
    const c = new Chess(baseFen);
    let lm: [Key, Key] | undefined;
    for (let i = 0; i < cursor && i < historySan.length; i++) {
      try {
        const res = c.move(historySan[i]);
        if (res) lm = [res.from as Key, res.to as Key];
      } catch {
        break;
      }
    }
    return { chess: c, lastMove: lm };
  }, [baseFen, historySan, cursor]);

  const currentEpd = useMemo(() => canonicalEpd(chess), [chess]);
  const entry = epdIndex[currentEpd];
  const legalMoves = useMemo(() => chess.moves(), [chess]);
  const selectedMove = legalMoves.includes(keyboardMove) ? keyboardMove : '';

  const matchingAppearances = useMemo(() => {
    if (!entry) return [];
    return entry.a
      .map((id) => appearancesById.get(id))
      .filter((a): a is Appearance => {
        if (!a) return false;
        if (colorFilter && a.hikaru_color !== colorFilter) return false;
        return matchesElo(a.opponent_elo, rivalElo.range);
      });
  }, [entry, appearancesById, colorFilter, rivalElo.range]);

  const hasEloFilter = rivalElo.range.min !== null || rivalElo.range.max !== null;
  const continuations = useMemo(() => {
    if (!entry) return [];
    const moves = colorFilter || hasEloFilter
      ? filteredContinuations(currentEpd, entry, matchingAppearances)
      : Object.entries(entry.m).map(([san, { n }]) => ({ san, n }));
    return moves.sort((a, b) => b.n - a.n);
  }, [entry, currentEpd, colorFilter, hasEloFilter, matchingAppearances]);

  function pushSan(san: string) {
    setInputErr(null);
    const test = new Chess(chess.fen());
    try {
      const mv = test.move(san);
      if (!mv) return;
      const nextHist = [...historySan.slice(0, cursor), mv.san];
      setHistorySan(nextHist);
      setCursor(nextHist.length);
    } catch {
      setInputErr({ message: 'Jugada ilegal: {move}', move: san });
    }
  }

  function handleBoardMove(from: string, to: string) {
    setInputErr(null);
    const test = new Chess(chess.fen());
    try {
      const mv = test.move({ from, to, promotion: 'q' });
      if (!mv) return;
      const nextHist = [...historySan.slice(0, cursor), mv.san];
      setHistorySan(nextHist);
      setCursor(nextHist.length);
    } catch {
      // ignore illegal drag
    }
  }

  function loadSequence(raw: string) {
    setInputErr(null);
    const tokens = raw
      .replace(/\{[^}]*\}/g, ' ')
      .replace(/\d+\.(\.\.)?/g, ' ')
      .trim()
      .split(/\s+/)
      .filter((t) => t && !['1-0', '0-1', '1/2-1/2', '*'].includes(t));
    const c = new Chess();
    const played: string[] = [];
    for (const tok of tokens) {
      try {
        const res = c.move(tok);
        if (!res) throw new Error(tok);
        played.push(res.san);
      } catch {
        setInputErr({ message: 'No se pudo aplicar «{move}» en la secuencia.', move: tok });
        return;
      }
    }
    setBaseFen(new Chess().fen());
    setHistorySan(played);
    setCursor(played.length);
  }

  function loadFen(raw: string) {
    setInputErr(null);
    const trimmed = raw.trim();
    if (!trimmed) return;
    const parts = trimmed.split(/\s+/);
    const fullFen = parts.length === 4 ? `${trimmed} 0 1` : trimmed;
    try {
      const c = new Chess(fullFen);
      setBaseFen(c.fen());
      setHistorySan([]);
      setCursor(0);
    } catch {
      setInputErr({ message: 'FEN o EPD inválido. Ejemplo: rnbqkbnr/pp1ppppp/2p5/8/4P3/8/PPPP1PPP/RNBQKBNR w KQkq -' });
    }
  }

  function resetBoard() {
    setBaseFen(new Chess().fen());
    setHistorySan([]);
    setCursor(0);
    setInputErr(null);
  }

  async function copyEpd() {
    try {
      await navigator.clipboard.writeText(currentEpd);
      setCopyStatus({ epd: currentEpd, message: 'EPD copiado.' });
    } catch {
      setCopyStatus({ epd: currentEpd, message: 'Selecciona el EPD para copiarlo manualmente.' });
    }
  }

  if (training) {
    return <TrainingTab appearancesById={appearancesById} rivalElo={rivalElo} onExit={() => setTraining(false)} />;
  }

  return (
    <section className="explorer-layout">
      <div className="explorer-left">
        <div className="panel">
          <div className="panel-title-row">
            <h2>{t('Tablero interactivo (con transposiciones)')}</h2>
            <button type="button" className="btn btn-secondary training-button" onClick={() => setTraining(true)}>
              {t('¿Qué jugó Hikaru?')}
            </button>
          </div>

          {linkedPosition === 'invalid' && (
            <p className="error-inline" role="alert">{t('El enlace contiene una posición inválida. Puedes jugar desde la posición inicial.')}</p>
          )}

          <ChessgroundBoard
            fen={chess.fen()}
            orientation={orientation}
            interactive={true}
            lastMove={lastMove}
            onMove={handleBoardMove}
          />

          <div className="board-controls">
            <button type="button" className="btn btn-ghost" onClick={resetBoard} title={t('Reiniciar')}>
              <RotateCcw size={15} />{' ' + t('Reiniciar')}
            </button>
            <button
              type="button"
              className="btn btn-ghost"
              onClick={() => setCursor((c) => Math.max(0, c - 1))}
              aria-label={t('Jugada anterior')}
              disabled={cursor === 0}
            >
              <ChevronLeft size={16} />
            </button>
            <button
              type="button"
              className="btn btn-ghost"
              onClick={() => setCursor((c) => Math.min(historySan.length, c + 1))}
              aria-label={t('Jugada siguiente')}
              disabled={cursor >= historySan.length}
            >
              <ChevronRight size={16} />
            </button>
            <button
              type="button"
              className="btn btn-ghost"
              onClick={() => setOrientation((o) => (o === 'white' ? 'black' : 'white'))}
            >
              <RotateCw size={15} />{' ' + t('Girar')}
            </button>
          </div>

          <CopyPositionLink fen={chess.fen()} orientation={orientation} />

          <RivalEloFilter {...rivalElo} />

          <details className="keyboard-moves">
            <summary>{t('Jugar con teclado')}</summary>
            <form className="input-row" onSubmit={(event) => {
              event.preventDefault();
              if (selectedMove) {
                pushSan(selectedMove);
                setKeyboardMove('');
              }
            }}>
              <select aria-label={t('Jugada legal')} value={selectedMove} onChange={(event) => setKeyboardMove(event.target.value)}>
                <option value="">{legalMoves.length ? t('Elige una jugada') : t('Sin jugadas legales')}</option>
                {legalMoves.map((san) => <option key={san}>{san}</option>)}
              </select>
              <button type="submit" className="btn btn-secondary" disabled={!selectedMove}>{t('Jugar')}</button>
            </form>
            <p className="muted-sm" role="status">
              {lastMove && t('Última jugada: {move}.', { move: historySan[cursor - 1] }) + ' '}
              {t('Turno de {color}.', { color: t(chess.turn() === 'w' ? 'Blancas' : 'Negras') })}
            </p>
          </details>

          <div className="quick-lines">
            {QUICK_LINES.map((ql) => (
              <button
                key={ql.label}
                type="button"
                className="chip-btn"
                onClick={() => loadSequence(ql.moves.join(' '))}
              >
                {t(ql.label)}
              </button>
            ))}
          </div>

          <div className="explorer-inputs">
            <div className="input-row">
              <input
                aria-label={t('Secuencia de jugadas')}
                value={seqInput}
                onChange={(e) => setSeqInput(e.target.value)}
                placeholder={t('Secuencia SAN (ej. 1.e4 c6 2.d4 d5)')}
                onKeyDown={(e) => e.key === 'Enter' && loadSequence(seqInput)}
              />
              <button type="button" className="btn btn-secondary" onClick={() => loadSequence(seqInput)}>
                {t('Cargar jugadas')}
              </button>
            </div>
            <div className="input-row">
              <input
                aria-label={t('Posición FEN o EPD')}
                value={fenInput}
                onChange={(e) => setFenInput(e.target.value)}
                placeholder={t('Importar FEN o EPD de 4 campos')}
                onKeyDown={(e) => e.key === 'Enter' && loadFen(fenInput)}
              />
              <button type="button" className="btn btn-secondary" onClick={() => loadFen(fenInput)}>
                {t('Importar FEN')}
              </button>
            </div>
            {inputErr && <div className="error-inline" role="alert">{t(inputErr.message, inputErr.move === undefined ? undefined : { move: inputErr.move })}</div>}
          </div>

          <div className="epd-bar">
            <code className="epd-code">{currentEpd}</code>
            <button type="button" className="btn btn-ghost btn-xs" onClick={copyEpd}>
              <Copy size={13} />{' ' + t('Copiar EPD')}
            </button>
          </div>
          {copyStatus?.epd === currentEpd && <p className="muted-sm" role="status">{t(copyStatus.message)}</p>}
        </div>

        <div className="panel">
          <h3>{t('Continuaciones jugadas en Slowkaru (')}{continuations.length})</h3>
          {historySan.length > 0 && (
            <div className="current-line-box">
              {historySan.slice(0, cursor).map((s, i) => (
                <button
                  key={i}
                  type="button"
                  className="move-chip"
                  onClick={() => setCursor(i + 1)}
                >
                  {i % 2 === 0 ? `${Math.floor(i / 2) + 1}. ` : ''}
                  {s}
                </button>
              ))}
            </div>
          )}
          {continuations.length === 0 ? (
            <p className="muted-sm">{t('No hay continuaciones registradas desde esta posición.')}</p>
          ) : (
            <div className="cont-list">
              {continuations.map(({ san, n }) => {
                const pct = Math.round((n / Math.max(1, matchingAppearances.length)) * 100);
                return (
                  <button
                    key={san}
                    type="button"
                    className="cont-row"
                    onClick={() => pushSan(san)}
                  >
                    <span className="cont-san">{san}</span>
                    <div className="cont-bar-track">
                      <div className="cont-bar-fill" style={{ width: `${pct}%` }} />
                    </div>
                    <span className="cont-count">{n} {n === 1 ? t('partida') : t('partidas')}</span>
                  </button>
                );
              })}
            </div>
          )}
        </div>
      </div>

      <div className="explorer-right">
        <div className="panel">
          <div className="panel-title-row">
            <h2>{t('Partidas que alcanzan esta posición (')}{matchingAppearances.length})</h2>
            <div className="inline-filters">
              <select aria-label={t('Color de Hikaru')} value={colorFilter} onChange={(e) => setColorFilter(e.target.value)}>
                <option value="">{t('Cualquier color')}</option>
                <option value="white">{t('Hikaru con blancas')}</option>
                <option value="black">{t('Hikaru con negras')}</option>
              </select>
            </div>
          </div>

          {matchingAppearances.length === 0 ? (
            <div className="empty-box">
              {t('Ninguna partida jugada de Slowkaru alcanza exactamente esta posición con los filtros actuales. Prueba a retroceder una jugada o quitar el filtro de color/ELO.')}
            </div>
          ) : (
            <GameResults items={matchingAppearances} onOpenBoard={onOpenBoard} layout="cards-stack" />
          )}
        </div>
      </div>
    </section>
  );
}
