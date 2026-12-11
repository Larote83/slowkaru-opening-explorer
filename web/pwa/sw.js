const { version, files } = __PRECACHE__;
const scope = new URL(self.registration.scope);
const cachePrefix = `slowkaru:${scope.href}:`;
const cacheName = cachePrefix + version;
const assets = new Map(files.map(([path, integrity]) => [new URL(path, scope).href, integrity]));

function installationRequest(url, integrity) {
  return new Request(url, { cache: 'reload', integrity });
}

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(cacheName);
    try {
      // The new snapshot must be complete before it can replace the active worker.
      await cache.addAll([...assets].map(([url, integrity]) => installationRequest(url, integrity)));
    } catch (error) {
      await caches.delete(cacheName);
      throw error;
    }
  })());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys
      .filter((key) => key.startsWith(cachePrefix) && key !== cacheName)
      .map((key) => caches.delete(key)));
    await self.clients.claim();
  })());
});

self.addEventListener('message', (event) => {
  if (event.data === 'ACTIVATE_UPDATE') event.waitUntil(self.skipWaiting());
});

self.addEventListener('fetch', (event) => {
  if (event.request.method !== 'GET') return;
  const url = new URL(event.request.url);
  if (url.origin !== scope.origin || !url.pathname.startsWith(scope.pathname)) return;
  if (event.request.mode === 'navigate' && url.pathname === scope.pathname) {
    url.pathname += 'index.html';
  }
  url.search = '';
  const integrity = assets.get(url.href);
  if (!integrity) return;

  event.respondWith((async () => {
    const cache = await caches.open(cacheName);
    const cached = await cache.match(url.href);
    if (cached) return cached;
    // Keep the version coherent even if the browser evicts an individual file.
    const response = await fetch(installationRequest(url.href, integrity));
    if (response.ok) await cache.put(url.href, response.clone());
    return response;
  })());
});
