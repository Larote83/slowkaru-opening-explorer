import type { Message } from '../i18n/messages';
import { useLanguage } from '../i18n/LanguageProvider';
import { useMemo, useState } from 'react';
import { Chess, type Move } from 'chess.js';
import type { Appearance } from '../types';
import type { EloRange } from '../utils/elo';
import { pickTrainingQuestion, trainingCandidates, type TrainingQuestion } from '../utils/training';
import { ChessgroundBoard } from './ChessgroundBoard';
import { RivalEloFilter, type RivalEloFilterProps } from './RivalEloFilter';
import { VideoLink } from './VideoLink';

interface TrainingTabProps {
  appearancesById: Map<number, Appearance>;
  rivalElo: RivalEloFilterProps;
  onExit: () => void;
}

const promotionNames: Record<string, Message> = { q: 'Dama', r: 'Torre', b: 'Alfil', n: 'Caballo' };

export function TrainingTab({ appearancesById, rivalElo, onExit }: TrainingTabProps) {
  const { t } = useLanguage();
  const { range } = rivalElo;

  return (
    <section className="panel training-layout" aria-labelledby="training-title">
      <div className="panel-title-row">
        <h2 id="training-title">{t('¿Qué jugó Hikaru?')}</h2>
        <button type="button" className="btn btn-ghost training-button" onClick={onExit}>{t('Volver al tablero')}</button>
      </div>
      <RivalEloFilter {...rivalElo} />
      <TrainingDeck key={`${range.min}:${range.max}`} appearancesById={appearancesById} range={range} />
    </section>
  );
}

function TrainingDeck({ appearancesById, range }: { appearancesById: Map<number, Appearance>; range: EloRange }) {
  const { t } = useLanguage();
  const candidates = useMemo(() => trainingCandidates(appearancesById.values(), range), [appearancesById, range]);
  const [question, setQuestion] = useState(() => pickTrainingQuestion(candidates));
  const [canSkip, setCanSkip] = useState(candidates.length > 1);

  if (!question) {
    return <p role="status">{t('No hay posiciones de práctica para este rango de ELO.')}</p>;
  }

  return (
    <TrainingRound key={question.id} question={question} onNext={canSkip ? () => {
      const next = pickTrainingQuestion(candidates, question);
      if (next) setQuestion(next);
      else setCanSkip(false);
    } : undefined} />
  );
}

function TrainingRound({ question, onNext }: { question: TrainingQuestion; onNext?: () => void }) {
  const { t } = useLanguage();
  const { answer, fen, game } = question;
  const [result, setResult] = useState<'wrong' | 'correct' | 'revealed' | null>(null);
  const [boardReset, setBoardReset] = useState(0);
  const [promotions, setPromotions] = useState<Move[]>([]);
  const [keyboardMove, setKeyboardMove] = useState('');
  const legalMoves = useMemo(() => new Chess(fen).moves({ verbose: true }), [fen]);
  const complete = result === 'correct' || result === 'revealed';
  const white = answer.color === 'w';

  function guess(move: Move) {
    setPromotions([]);
    setKeyboardMove('');
    if (move.lan === answer.lan) {
      setResult('correct');
    } else {
      setResult('wrong');
      setBoardReset((count) => count + 1);
    }
  }

  function handleBoardMove(from: string, to: string) {
    const choices = legalMoves.filter((move) => move.from === from && move.to === to);
    if (choices.length === 1) {
      guess(choices[0]);
    } else {
      setPromotions(choices);
      setBoardReset((count) => count + 1);
    }
  }

  return (
    <>
      <p className="training-turn">
        <strong>{t('Hikaru juega con {color}', { color: t(white ? 'blancas' : 'negras') })}</strong>
        <span className="badge badge-info">{t('ELO del rival') + ' '}{game.opponent_elo ?? t('desconocido')}</span>
      </p>
      <ChessgroundBoard
        key={boardReset}
        fen={complete ? answer.after : fen}
        orientation={white ? 'white' : 'black'}
        interactive={!complete && promotions.length === 0}
        lastMove={complete ? [answer.from, answer.to] : undefined}
        onMove={handleBoardMove}
      />
      {promotions.length > 0 && !complete && (
        <div className="training-actions" role="group" aria-label={t('Elige la pieza para coronar')}>
          {promotions.map((move) => (
            <button type="button" key={move.lan} className="btn btn-ghost training-button" onClick={() => guess(move)}>
              {move.promotion && t(promotionNames[move.promotion])}
            </button>
          ))}
          <button type="button" className="btn btn-ghost training-button" onClick={() => setPromotions([])}>{t('Cancelar')}</button>
        </div>
      )}
      <p className="training-status" role="status">
        {result === 'wrong' && t('Esa jugada no coincide con la de esta partida. Puedes volver a intentarlo.')}
        {complete && <>{result === 'correct' ? t('¡Acertaste!') + ' ' : ''}{t('Hikaru jugó') + ' '}<strong>{answer.san}</strong>.</>}
        {result === null && t('Toca o arrastra una pieza para probar una jugada.')}
      </p>
      <div className="training-actions">
        <button type="button" className="btn btn-secondary training-button" disabled={complete} onClick={() => {
          setPromotions([]);
          setResult('revealed');
        }}>
          {t('Revelar jugada')}
        </button>
        {onNext && <button type="button" className="btn btn-ghost training-button" onClick={onNext}>{t('Otra posición')}</button>}
      </div>
      {complete ? (
        <div className="training-actions training-source">
          <span>{game.episode_label}</span>
          {game.youtube_game_url && (
            <VideoLink href={game.youtube_game_url} className="btn btn-ghost training-button">{t('Ver partida en YouTube')}</VideoLink>
          )}
        </div>
      ) : (
        <details className="keyboard-moves">
          <summary>{t('Jugar con teclado')}</summary>
          <form className="input-row" onSubmit={(event) => {
            event.preventDefault();
            const move = legalMoves.find(({ lan }) => lan === keyboardMove);
            if (move) guess(move);
          }}>
            <select aria-label={t('Jugada legal')} value={keyboardMove} onChange={(event) => setKeyboardMove(event.target.value)}>
              <option value="">{t('Elige una jugada')}</option>
              {legalMoves.map(({ lan, san }) => <option key={lan} value={lan}>{san}</option>)}
            </select>
            <button type="submit" className="btn btn-ghost training-button" disabled={!keyboardMove}>{t('Jugar')}</button>
          </form>
        </details>
      )}
    </>
  );
}
