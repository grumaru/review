/* 그루마루 앱 서비스 워커 v2 — 화면 파일만 저장해 두고, 문항·기록은 항상 Firebase에서 새로 받음 */
const CACHE = 'grumaru-v5';
const SHELL = ['./', './index.html', './manifest.json', './icons/icon-192.png', './icons/icon-512.png',
  './icons/icon-maskable-512.png', './icons/apple-touch-icon.png', './icons/favicon-48.png'];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => Promise.all(SHELL.map((u) => c.add(u).catch(() => null)))).then(() => self.skipWaiting()));
});
self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  // Firebase 데이터·로그인·앱스크립트는 절대 저장하지 않음 (Firebase가 알아서 기기에 보관)
  if (/googleapis\.com$|firebaseio\.com$|firebaseapp\.com$|(^|\.)script\.google(usercontent)?\.com$|googleusercontent\.com$/.test(url.hostname)) return;
  // 화면(index.html): 인터넷이 되면 항상 최신, 안 되면 저장본
  if (req.mode === 'navigate') {
    e.respondWith(fetch(req).then((res) => { const copy = res.clone(); caches.open(CACHE).then((c) => c.put('./index.html', copy)); return res; })
      .catch(() => caches.match('./index.html')));
    return;
  }
  // 아이콘·글꼴·스타일·Firebase 프로그램 파일: 저장본을 먼저 보여 주고 뒤에서 새로 받음
  if (url.origin === location.origin || /cdn\.tailwindcss\.com|cdn\.jsdelivr\.net/.test(url.hostname) || (url.hostname === 'www.gstatic.com' && url.pathname.startsWith('/firebasejs/'))) {
    e.respondWith(caches.open(CACHE).then((c) => c.match(req).then((hit) => {
      const net = fetch(req).then((res) => { if (res && (res.ok || res.type === 'opaque')) c.put(req, res.clone()); return res; }).catch(() => hit);
      return hit || net;
    })));
  }
});
