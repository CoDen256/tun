/* kvern's service worker (task 4.8), the same pass-through one ore has.
   It exists so the platform treats /kvern/ as an installable app; it caches
   nothing and serves nothing itself. Every request goes to the network
   exactly as it would without it — a search is always the server's answer,
   and a cached page would show yesterday's crawl. */
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', ev => ev.waitUntil(self.clients.claim()));
self.addEventListener('fetch', () => { /* network only: no respondWith */ });
