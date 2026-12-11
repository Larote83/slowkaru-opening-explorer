import { useLanguage } from '../i18n/LanguageProvider';
import { useState } from 'react';
import { Link2 } from 'lucide-react';
import { makePositionLink, type SharedPosition } from '../utils/positionLink';

export function CopyPositionLink(position: SharedPosition) {
  const { t } = useLanguage();
  const [copy, setCopy] = useState<(SharedPosition & { manualUrl?: string }) | null>(null);
  const feedback = copy?.fen === position.fen && copy.orientation === position.orientation ? copy : null;

  async function copyLink() {
    const url = makePositionLink(window.location.href, position);
    try {
      await navigator.clipboard.writeText(url);
      setCopy(position);
    } catch {
      setCopy({ ...position, manualUrl: url });
    }
  }

  return (
    <div className="position-share">
      <button type="button" className="btn btn-ghost" onClick={copyLink}>
        <Link2 aria-hidden="true" size={16} />{' ' + t('Copiar enlace')}
      </button>
      {feedback && (
        <p className="muted-sm" role="status">
          {feedback.manualUrl ? t('Selecciona el enlace y cópialo.') : t('Enlace copiado.')}
        </p>
      )}
      {feedback?.manualUrl && (
        <input
          type="text"
          inputMode="none"
          aria-label={t('Enlace a esta posición')}
          value={feedback.manualUrl}
          readOnly
          onFocus={(event) => event.currentTarget.select()}
          onKeyDown={(event) => {
            if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') event.stopPropagation();
          }}
        />
      )}
    </div>
  );
}
