// Offline support. The app page is fetched fresh when online (so updates arrive),
// and served from the cache when offline. Bump VERSION on every release.
// Voice clips live in their own cache that survives releases, so they are downloaded once.
const VERSION = 'kita-alef-v47';
const AUDIO = 'kita-audio-v5';  // bump when existing clip files are replaced
const CORE = ['./', 'index.html', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png', 'icon-180.png',
  'fonts/fredoka-hebrew-600-normal.woff2', 'fonts/fredoka-latin-600-normal.woff2', 'fonts/rubik-hebrew-500-normal.woff2', 'fonts/rubik-hebrew-700-normal.woff2', 'fonts/rubik-hebrew-900-normal.woff2', 'fonts/rubik-latin-500-normal.woff2', 'fonts/rubik-latin-700-normal.woff2', 'fonts/rubik-latin-900-normal.woff2'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(VERSION).then(c => c.addAll(CORE)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k !== VERSION && k !== AUDIO).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  // the update button asks the server directly; never answer it from the cache
  if (url.searchParams.has('check')) return;
  // Page itself and the clip list: network first, cache as fallback.
  if (req.mode === 'navigate' || url.pathname.endsWith('/audio/index.json')) {
    const key = req.mode === 'navigate' ? 'index.html' : req;
    // no-cache: always ask the server for a fresh copy (GitHub Pages lets browsers keep pages up to 10 minutes)
    e.respondWith(fetch(req, { cache: 'no-cache' }).then(r => {
      if (r.ok) { const copy = r.clone(); caches.open(VERSION).then(c => c.put(key, copy)); }
      return r;
    }).catch(() => caches.match(key)));
    return;
  }
  // Voice clips: kept forever in their own cache (file names change when the text changes).
  if (url.pathname.includes('/audio/') && url.pathname.endsWith('.mp3')) {
    e.respondWith(caches.open(AUDIO).then(c => c.match(req).then(hit => hit || fetch(req).then(r => {
      if (r.ok) c.put(req, r.clone());
      return r;
    }))));
    return;
  }
  // Everything else (icons, fonts): cache first, then network, and keep a copy.
  e.respondWith(caches.match(req).then(hit => hit || fetch(req).then(r => {
    if (r.ok || r.type === 'opaque') {
      const copy = r.clone();
      caches.open(VERSION).then(c => c.put(req, copy));
    }
    return r;
  })));
});
