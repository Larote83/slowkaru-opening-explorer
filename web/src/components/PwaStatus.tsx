/// <reference types="vite/client" />

import type { Message } from '../i18n/messages';
import { useLanguage } from '../i18n/LanguageProvider';

import { useContext, useEffect, useState } from 'react';
import { OnlineContext } from '../utils/connection';

const supported = import.meta.env.PROD && 'serviceWorker' in navigator;

export function PwaStatus() {
  const { t } = useLanguage();
  const online = useContext(OnlineContext);
  const [registration, setRegistration] = useState<ServiceWorkerRegistration | null>(null);
  const [ready, setReady] = useState(() => supported && Boolean(navigator.serviceWorker.controller));
  const [waiting, setWaiting] = useState<ServiceWorker | null>(null);
  const [checking, setChecking] = useState(false);
  const [applying, setApplying] = useState(false);
  const [notice, setNotice] = useState<Message | ''>('');

  useEffect(() => {
    if (!supported) return;

    const container = navigator.serviceWorker;
    const lifetime = new AbortController();
    const options = { signal: lifetime.signal };
    let controller = container.controller;

    container.addEventListener('controllerchange', () => {
      const wasControlled = Boolean(controller);
      controller = container.controller;
      setReady(Boolean(controller));
      setWaiting(null);
      setApplying(false);
      if (controller) {
        setNotice('');
        if (wasControlled) window.location.reload();
      }
    }, options);

    void container.register('./sw.js', { scope: './', updateViaCache: 'none' }).then((activeRegistration) => {
      if (lifetime.signal.aborted) return;

      setRegistration(activeRegistration);
      if (container.controller) setWaiting(activeRegistration.waiting);

      let observed: ServiceWorker | null = null;
      function watchInstallation() {
        const worker = activeRegistration.installing;
        if (!worker || observed === worker) return;
        observed = worker;
        const showState = () => {
          if (worker.state === 'installed' && container.controller) {
            setWaiting(worker);
            setNotice('');
          } else if (worker.state === 'redundant' && !activeRegistration.waiting) {
            setNotice(container.controller
              ? 'La actualización no se pudo descargar. La versión guardada sigue disponible.'
              : 'No se pudo preparar el acceso sin conexión. Puedes volver a intentarlo.');
          }
        };
        worker.addEventListener('statechange', showState, options);
        showState();
      }
      activeRegistration.addEventListener('updatefound', watchInstallation, options);
      watchInstallation();

      const checkWhenVisible = () => {
        if (navigator.onLine && document.visibilityState === 'visible' && !activeRegistration.installing) {
          void activeRegistration.update().catch(() => undefined);
        }
      };
      document.addEventListener('visibilitychange', checkWhenVisible, options);
      window.addEventListener('online', checkWhenVisible, options);
    }).catch(() => {
      if (!lifetime.signal.aborted && !controller) {
        setNotice('El navegador no pudo preparar el acceso sin conexión.');
      }
    });

    return () => lifetime.abort();
  }, []);

  async function checkForUpdate() {
    if (!registration) return;
    if (registration.waiting) {
      setWaiting(registration.waiting);
      return;
    }
    setChecking(true);
    setNotice('');
    try {
      await registration.update();
      if (registration.waiting) setWaiting(registration.waiting);
      else if (!registration.installing) setNotice('Ya tienes la última versión.');
    } catch {
      setNotice('No se pudo comprobar si hay una actualización.');
    } finally {
      setChecking(false);
    }
  }

  function applyUpdate() {
    const update = registration?.waiting ?? waiting;
    if (update?.state !== 'installed') {
      setWaiting(null);
      return;
    }
    setApplying(true);
    update.postMessage('ACTIVATE_UPDATE');
  }

  if (!supported && online) return null;

  return (
    <aside className="pwa-status" aria-label={t('Acceso sin conexión')}>
      <div role="status">
        {!online && (
          <p>
            <strong>{t('Sin conexión.')}</strong>{' '}
            {ready && t('Puedes consultar el tablero y el índice.') + ' '}
            {t('Los vídeos de YouTube requieren Internet.')}
          </p>
        )}
        {online && (
          <p>
            {waiting
              ? t('Hay una versión nueva lista. Al actualizar, la página se volverá a abrir.')
              : notice ? t(notice) : ready ? t('Tablero e índice disponibles sin conexión.') : t('Preparando el acceso sin conexión…')}
          </p>
        )}
      </div>
      {waiting ? (
        <button type="button" className="btn btn-secondary" disabled={applying} onClick={applyUpdate}>
          {applying ? t('Actualizando…') : t('Actualizar ahora')}
        </button>
      ) : registration && online && (
        <button type="button" className="btn btn-ghost btn-xs" disabled={checking} onClick={checkForUpdate}>
          {checking ? t('Buscando…') : t('Buscar actualizaciones')}
        </button>
      )}
    </aside>
  );
}
