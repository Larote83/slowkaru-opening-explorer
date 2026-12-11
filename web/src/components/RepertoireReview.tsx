import { repertoireLineLabel } from '../i18n/catalogText';
import { useLanguage } from '../i18n/LanguageProvider';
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
  const { t, language } = useLanguage();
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
        <h2 id={titleId} ref={titleRef} tabIndex={-1}>{t('Tarjetas de mi repertorio')}</h2>
        <button type="button" className="btn btn-ghost rep-review-button" onClick={onExit}>
          <ArrowLeft size={16} aria-hidden="true" />{' ' + t('Volver al repertorio')}
        </button>
      </div>
      <div className="rep-review-filters">
        <label className="rep-review-picker">
          <span className="meta-k">{t('Apertura para repasar')}</span>
          <select value={lineId} onChange={(event) => setLineId(event.target.value)}>
            <option value="">{t('Todo mi repertorio')}</option>
            {items.map((item) => <option value={item.id} key={item.id}>{repertoireLineLabel(item, language, t)}</option>)}
          </select>
        </label>
        <label className="checkbox-label">
          <input type="checkbox" checked={ignoreElo} onChange={(event) => setIgnoreElo(event.target.checked)} />
          {t('Incluir todos los ELO')}
        </label>
      </div>
      <ReviewDeck key={`${lineId}:${ignoreElo}`} cards={cards} />
    </section>
  );
}

function ReviewDeck({ cards }: { cards: RepertoireCard[] }) {
  const { t, localized } = useLanguage();
  const [index, setIndex] = useState(0);
  const [revealed, setRevealed] = useState(false);
  const card = cards[index];

  function goTo(next: number) {
    setIndex(next);
    setRevealed(false);
  }

  if (!card) return <p className="empty-box" role="status">{t('No hay tarjetas para esta selección.')}</p>;

  const { answer, game } = card;
  const white = answer.color === 'w';
  const last = index === cards.length - 1;

  return (
    <>
      <div className="rep-review-meta">
        <span className="muted-sm" role="status">{t('Tarjeta') + ' '}{index + 1}{' ' + t('de') + ' '}{cards.length}</span>
        <strong>{localized(game.family_es, game.family_en)}</strong>
        <span>{t('Hikaru con {color} · ELO del rival {rating}', {
          color: t(white ? 'blancas' : 'negras'),
          rating: game.opponent_elo ?? t('desconocido'),
        })}</span>
      </div>
      <ChessgroundBoard
        key={card.id}
        fen={revealed ? answer.after : answer.before}
        orientation={white ? 'white' : 'black'}
        lastMove={revealed ? [answer.from, answer.to] : undefined}
      />
      <p className="rep-review-answer" role="status">
        {revealed ? <>{t('Hikaru jugó') + ' '}<strong>{answer.san}</strong>.</> : t('Piensa qué jugó Hikaru en esta posición.')}
      </p>
      <div className="board-controls rep-review-actions">
        <button type="button" className="btn btn-ghost rep-review-button" disabled={index === 0} onClick={() => goTo(index - 1)}>
          {t('Anterior')}
        </button>
        <button type="button" className="btn btn-secondary rep-review-button" onClick={() => setRevealed((value) => !value)}>
          {revealed ? t('Ocultar jugada') : t('Revelar jugada')}
        </button>
        <button type="button" className="btn btn-ghost rep-review-button" disabled={cards.length === 1} onClick={() => goTo(last ? 0 : index + 1)}>
          {last && cards.length > 1 ? t('Volver al inicio') : t('Siguiente')}
        </button>
      </div>
    </>
  );
}
