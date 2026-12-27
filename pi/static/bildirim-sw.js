/* Yalnız telefon bildirimi göstermek için: Android ve iOS sayfadan doğrudan bildirim açtırmıyor. Önbellek ve arka plan işi yok. */
self.addEventListener('notificationclick', (e) => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((l) => l[0]?.focus()));
});
