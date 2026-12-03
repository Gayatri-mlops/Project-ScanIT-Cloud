
self.addEventListener('install', () => self.skipWaiting());

self.addEventListener('activate', event => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener('fetch', event => {
  if (event.request.mode !== 'navigate') return;
  const url = new URL(event.request.url);
  if (url.origin !== self.location.origin || url.pathname !== '/') return;

  event.respondWith(
    fetch(event.request).catch(() => new Response(
      '<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1"><title>ScanIT offline</title><h1>ScanIT is offline</h1><p>Connect to the server to scan. No allergy result is available offline.</p>',
      {
        status: 503,
        headers: {'Content-Type': 'text/html; charset=utf-8'}
      }
    ))
  );
});
