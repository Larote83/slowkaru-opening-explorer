import { useState } from 'react';
import { Link2 } from 'lucide-react';
import { makePositionLink, type SharedPosition } from '../utils/positionLink';

export function CopyPositionLink(position: SharedPosition) {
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
        <Link2 aria-hidden="true" size={16} /> Copiar enlace
      </button>
      {feedback && (
        <p className="muted-sm" role="status">
          {feedback.manualUrl ? 'Selecciona el enlace y cópialo.' : 'Enlace copiado.'}
        </p>
      )}
      {feedback?.manualUrl && (
        <input
          type="text"
          inputMode="none"
          aria-label="Enlace a esta posición"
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
