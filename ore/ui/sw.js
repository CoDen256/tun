/* Øre's service worker (ore-trainer "installable", task 4.9).
   It exists so the platform treats /ore/ as an installable app; it caches
   nothing and serves nothing itself. Every request goes to the network
   exactly as it would without it — audio, answers and settings are always
   the server's (the spec's "no offline mode beyond what the platform
   requires for installability"). */
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', ev => ev.waitUntil(self.clients.claim()));
self.addEventListener('fetch', () => { /* network only: no respondWith */ });
