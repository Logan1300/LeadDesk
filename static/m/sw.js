/* LeadDesk phone app service worker: opens offline, and shows alerts sent by your laptop. */
const VERSION = 'ld-m-4.3.1';
const SHELL = ['/m/', '/m/app.js', '/m/app.css', '/m/manifest.webmanifest', '/m/icons/icon-192.png', '/m/icons/icon.svg', '/m/icons/maskable-192.png', '/m/icons/badge-96.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(VERSION).then(c => c.addAll(SHELL).catch(() => { })).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== VERSION).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});

self.addEventListener('fetch', e => {
  const req = e.request;
  const url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== location.origin || url.pathname.startsWith('/api/')) return;  // data is handled by the app
  if (req.mode === 'navigate') {
    // network first (so a Cloudflare sign-in page can appear), saved app when offline
    e.respondWith(fetch(req).catch(() => caches.match('/m/')));
    return;
  }
  if (url.pathname.startsWith('/m/')) {
    e.respondWith(caches.open(VERSION).then(async c => {
      const hit = await c.match(req);
      const net = fetch(req).then(r => { if (r.ok && r.type === 'basic') c.put(req, r.clone()); return r; }).catch(() => hit);
      return hit || net;
    }));
  }
});

self.addEventListener('push', e => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch (x) { d = { title: 'LeadDesk', body: e.data ? e.data.text() : '' }; }
  const tasks = [self.registration.showNotification(d.title || 'LeadDesk', {
    body: d.body || '', tag: d.tag || undefined, renotify: !!d.tag, data: { url: d.url || '/m/' },
    icon: '/m/icons/icon-192.png', badge: '/m/icons/badge-96.png', timestamp: Date.now(),
    requireInteraction: d.cat === 'needs_you',
  })];
  if (typeof d.badge === 'number' && self.navigator && 'setAppBadge' in self.navigator) {
    tasks.push((d.badge ? self.navigator.setAppBadge(d.badge) : self.navigator.clearAppBadge()).catch(() => { }));
  }
  e.waitUntil(Promise.all(tasks));
});

self.addEventListener('notificationclick', e => {
  e.notification.close();
  const target = new URL((e.notification.data && e.notification.data.url) || '/m/', location.origin).href;
  e.waitUntil((async () => {
    const wins = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    for (const w of wins) {
      if (new URL(w.url).pathname.startsWith('/m')) { await w.focus(); try { await w.navigate(target); } catch (x) { w.postMessage({ go: target }); } return; }
    }
    await self.clients.openWindow(target);
  })());
});
