import type { Message, Translate } from '../i18n/messages';
import { useLanguage } from '../i18n/LanguageProvider';
import { useId, useRef, useState, type FormEvent } from 'react';
import { ALL_ELO, parseEloRange, type EloRange } from '../utils/elo';

export interface RivalEloFilterProps {
  range: EloRange;
  bands: EloRange[];
  myLevel: EloRange | null;
  onChange: (range: EloRange) => void;
  onSaveMyLevel: (range: EloRange) => boolean;
}

const broadRanges = [
  { min: null, max: 799 },
  { min: null, max: 800 },
  { min: null, max: 1000 },
  { min: null, max: 1400 },
  { min: null, max: 1800 },
  { min: 600, max: 1000 },
  { min: 1000, max: 1400 },
  { min: 1400, max: 1800 },
  { min: 1800, max: null },
];

function rangeKey(range: EloRange): string {
  return `${range.min ?? ''}:${range.max ?? ''}`;
}

function rangeLabel({ min, max }: EloRange, t: Translate): string {
  if (min !== null && max !== null) return `${min}–${max}`;
  if (min !== null) return t('{min} o más', { min });
  if (max !== null) return max === 799 ? t('Menos de 800') : t('Hasta {max}', { max });
  return t('Cualquier ELO');
}

type Editor = { mode: 'range' | 'level'; min: string; max: string };

export function RivalEloFilter({ range, bands, myLevel, onChange, onSaveMyLevel }: RivalEloFilterProps) {
  const { t } = useLanguage();
  const id = useId();
  const [editor, setEditor] = useState<Editor | null>(null);
  const [error, setError] = useState<Message | ''>('');
  const [notice, setNotice] = useState<Message | ''>('');
  const editorTrigger = useRef<HTMLElement | null>(null);
  const currentKey = rangeKey(range);
  const choices = [ALL_ELO, ...bands, ...broadRanges];
  const knownRange = choices.some((choice) => rangeKey(choice) === currentKey);
  const usingMyLevel = myLevel !== null && rangeKey(myLevel) === currentKey;

  function openEditor(mode: Editor['mode'], current: EloRange, trigger: HTMLElement) {
    editorTrigger.current = trigger;
    setError('');
    setNotice('');
    setEditor({ mode, min: current.min?.toString() ?? '', max: current.max?.toString() ?? '' });
  }

  function closeEditor() {
    setEditor(null);
    setError('');
    editorTrigger.current?.focus();
  }

  function submitRange(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!editor) return;
    const parsed = parseEloRange(editor.min, editor.max);
    if (!parsed) {
      setError('Usa números enteros y un mínimo que no supere al máximo.');
      return;
    }
    if (editor.mode === 'level') {
      if (parsed.min === null || parsed.max === null) {
        setError('Indica el ELO mínimo y el máximo para guardar Mi nivel.');
        return;
      }
      if (!onSaveMyLevel(parsed)) setNotice('El navegador no pudo guardar el rango. Está disponible en esta sesión.');
    } else {
      onChange(parsed);
    }
    closeEditor();
  }

  return (
    <div className="rival-elo-filter">
      <div className="rival-elo-controls">
        <div className="rival-elo-picker">
          <label className="meta-k" htmlFor={id}>{t('ELO del rival')}</label>
          <select
            id={id}
            value={editor?.mode === 'range' ? 'custom' : currentKey}
            onChange={(event) => {
              const selected = event.target.value;
              if (selected === 'custom') {
                openEditor('range', range, event.currentTarget);
              } else {
                setEditor(null);
                onChange(choices.find((choice) => rangeKey(choice) === selected) ?? range);
              }
            }}
          >
            <option value={rangeKey(ALL_ELO)}>{t('Cualquier ELO')}</option>
            {!knownRange && <option value={currentKey}>{rangeLabel(range, t)}</option>}
            <optgroup label={t('Tramos de 200 puntos')}>
              {bands.map((band) => <option key={rangeKey(band)} value={rangeKey(band)}>{rangeLabel(band, t)}</option>)}
            </optgroup>
            <optgroup label={t('Rangos amplios')}>
              {broadRanges.map((band) => <option key={rangeKey(band)} value={rangeKey(band)}>{rangeLabel(band, t)}</option>)}
            </optgroup>
            <option value="custom">{t('Rango personalizado…')}</option>
          </select>
        </div>
        <button
          type="button"
          className={`btn ${usingMyLevel ? 'btn-secondary' : 'btn-ghost'}`}
          aria-pressed={usingMyLevel}
          onClick={(event) => {
            if (myLevel) {
              setEditor(null);
              onChange(usingMyLevel ? ALL_ELO : myLevel);
            } else {
              openEditor('level', range, event.currentTarget);
            }
          }}
        >
          {t('Mi nivel')}
        </button>
        {myLevel && (
          <button type="button" className="btn btn-ghost" onClick={(event) => openEditor('level', myLevel, event.currentTarget)}>
            {t('Editar mi nivel')}
          </button>
        )}
      </div>
      {editor && (
        <form className="rival-elo-editor" onSubmit={submitRange} aria-label={editor.mode === 'level' ? t('Mi nivel') : t('Rango personalizado')}>
          {editor.mode === 'level' && <p className="muted-sm">{t('Tu rango se guarda en este navegador.')}</p>}
          <div className="dual-input">
            <label>
              <span className="meta-k">{t('ELO mínimo del rival')}</span>
              <input
                type="text"
                inputMode="numeric"
                value={editor.min}
                onChange={(event) => setEditor({ ...editor, min: event.target.value })}
              />
            </label>
            <label>
              <span className="meta-k">{t('ELO máximo del rival')}</span>
              <input
                type="text"
                inputMode="numeric"
                value={editor.max}
                onChange={(event) => setEditor({ ...editor, max: event.target.value })}
              />
            </label>
          </div>
          {error && <p className="error-inline" role="alert">{t(error)}</p>}
          <div className="rival-elo-controls">
            <button type="submit" className="btn btn-secondary">
              {editor.mode === 'level' ? t('Guardar mi nivel') : t('Aplicar rango')}
            </button>
            <button type="button" className="btn btn-ghost" onClick={closeEditor}>{t('Cancelar')}</button>
          </div>
        </form>
      )}
      {notice && <p className="muted-sm" role="status">{t(notice)}</p>}
    </div>
  );
}
