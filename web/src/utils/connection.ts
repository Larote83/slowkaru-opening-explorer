import { createContext, useEffect, useState } from 'react';

export const OnlineContext = createContext(true);

export function useOnlineStatus() {
  const [online, setOnline] = useState(() => navigator.onLine);

  useEffect(() => {
    const lifetime = new AbortController();
    const options = { signal: lifetime.signal };
    let activeCheck: AbortController | null = null;

    function refresh() {
      const previous = activeCheck;
      activeCheck = null;
      previous?.abort();

      if (!navigator.onLine) {
        setOnline(false);
        return;
      }

      // HEAD goes to the server even when the service worker can serve the page.
      const check = new AbortController();
      activeCheck = check;
      const timer = window.setTimeout(() => check.abort(), 5000);
      const finish = (reachable: boolean) => {
        if (check === activeCheck) setOnline(reachable);
      };
      void fetch('./manifest.webmanifest', {
        method: 'HEAD',
        cache: 'no-store',
        redirect: 'error',
        signal: check.signal,
      }).then((response) => finish(response.ok), () => finish(false))
        .finally(() => window.clearTimeout(timer));
    }

    window.addEventListener('online', refresh, options);
    window.addEventListener('offline', refresh, options);
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible') refresh();
    }, options);
    refresh();
    return () => {
      const pending = activeCheck;
      activeCheck = null;
      pending?.abort();
      lifetime.abort();
    };
  }, []);

  return online;
}
