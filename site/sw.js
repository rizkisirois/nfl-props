// Offline support: app files are cached; data is always fetched fresh first, cached copy used when offline.
const SHELL = 'shell-v3';
const FILES = ['./', 'index.html', 'styles.css', 'app.js', 'model.js', 'manifest.webmanifest', 'icons/icon-192.png'];
self.addEventListener('install', e => { e.waitUntil(caches.open(SHELL).then(c => c.addAll(FILES))); self.skipWaiting(); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== SHELL && k !== 'data').map(k => caches.delete(k))))); self.clients.claim(); });
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (url.origin !== location.origin || e.request.method !== 'GET') return;
  // network first for everything, so new data and app updates show up straight away
  e.respondWith(fetch(e.request).then(r => {
    const copy = r.clone();
    caches.open(url.pathname.includes('/data/') ? 'data' : SHELL).then(c => c.put(e.request, copy));
    return r;
  }).catch(() => caches.match(e.request)));
});
