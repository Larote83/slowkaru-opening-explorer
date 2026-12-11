import { useEffect, useId, useMemo, useRef, useState } from 'react';
import { ArrowLeft } from 'lucide-react';
import type { Appearance, RepertoireItem } from '../types';
import { repertoireCards, repertoireMatches, type RepertoireCard } from '../utils/repertoire';
import { ChessgroundBoard } from './ChessgroundBoard';

interface RepertoireReviewProps {
  appearances: Appearance[];
  items: RepertoireItem[];
  onExit: () => void;
}

export function RepertoireReview({ appearances, items, onExit }: RepertoireReviewProps) {
  const [lineId, setLineId] = useState('');
  const [ignoreElo, setIgnoreElo] = useState(false);
  const titleRef = useRef<HTMLHeadingElement>(null);
  const titleId = useId();
  const cards = useMemo(() => repertoireCards(repertoireMatches(
    appearances, lineId ? items.filter((line) => line.id === lineId) : items, ignoreElo,
  )), [appearances, items, lineId, ignoreElo]);

  useEffect(() => {
    titleRef.current?.focus();
  }, []);

  return (
    <section className="panel rep-review" aria-labelledby={titleId}>
      <div className="panel-title-row">
        <h2 id={titleId} ref={titleRef} tabIndex={-1}>Tarjetas de mi repertorio</h2>
        <button type="button" className="btn btn-ghost rep-review-button" onClick={onExit}>
          <ArrowLeft size={16} aria-hidden="true" /> Volver al repertorio
        </button>
      </div>
      <div className="rep-review-filters">
        <label className="rep-review-picker">
          <span className="meta-k">Apertura para repasar</span>
          <select value={lineId} onChange={(event) => setLineId(event.target.value)}>
            <option value="">Todo mi repertorio</option>
            {items.map((item) => <option value={item.id} key={item.id}>{item.label}</option>)}
          </select>
        </label>
        <label className="checkbox-label">
          <input type="checkbox" checked={ignoreElo} onChange={(event) => setIgnoreElo(event.target.checked)} />
          Incluir todos los ELO
        </label>
      </div>
      <ReviewDeck key={`${lineId}:${ignoreElo}`} cards={cards} />
    </section>
  );
}

function ReviewDeck({ cards }: { cards: RepertoireCard[] }) {
  const [index, setIndex] = useState(0);
  const [revealed, setRevealed] = useState(false);
  const card = cards[index];

  function goTo(next: number) {
    setIndex(next);
    setRevealed(false);
  }

  if (!card) return <p className="empty-box" role="status">No hay tarjetas para esta selección.</p>;

  const { answer, game } = card;
  const white = answer.color === 'w';
  const last = index === cards.length - 1;

  return (
    <>
      <div className="rep-review-meta">
        <span className="muted-sm" role="status">Tarjeta {index + 1} de {cards.length}</span>
        <strong>{game.family_es || game.family_en}</strong>
        <span>Hikaru con {white ? 'blancas' : 'negras'} · ELO del rival {game.opponent_elo ?? 'desconocido'}</span>
      </div>
      <ChessgroundBoard
        key={card.id}
        fen={revealed ? answer.after : answer.before}
        orientation={white ? 'white' : 'black'}
        lastMove={revealed ? [answer.from, answer.to] : undefined}
      />
      <p className="rep-review-answer" role="status">
        {revealed ? <>Hikaru jugó <strong>{answer.san}</strong>.</> : 'Piensa qué jugó Hikaru en esta posición.'}
      </p>
      <div className="board-controls rep-review-actions">
        <button type="button" className="btn btn-ghost rep-review-button" disabled={index === 0} onClick={() => goTo(index - 1)}>
          Anterior
        </button>
        <button type="button" className="btn btn-secondary rep-review-button" onClick={() => setRevealed((value) => !value)}>
          {revealed ? 'Ocultar jugada' : 'Revelar jugada'}
        </button>
        <button type="button" className="btn btn-ghost rep-review-button" disabled={cards.length === 1} onClick={() => goTo(last ? 0 : index + 1)}>
          {last && cards.length > 1 ? 'Volver al inicio' : 'Siguiente'}
        </button>
      </div>
    </>
  );
}
