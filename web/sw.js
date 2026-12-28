// Immer zuerst frisch laden, ohne Netz den letzten Stand zeigen.
const C = "stellenkompass-v1";
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET" || new URL(e.request.url).origin !== location.origin) return;
  e.respondWith(fetch(e.request).then((r) => {
    if (r.ok) { const k = r.clone(); e.waitUntil(caches.open(C).then((c) => c.put(e.request, k))); }
    return r;
  }).catch(async () => (await caches.open(C)).match(e.request).then((r) => r || Response.error())));
});
