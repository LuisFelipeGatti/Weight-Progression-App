const VERSAO = "v1";
const CACHE = `progressao-${VERSAO}`;
const ARQUIVOS_INICIAIS = [
  "/offline",
  "/static/css/style.css",
  "/static/manifest.json",
  "/static/icons/icon-192.png",
  "/static/icons/icon-512.png",
];

// Instalação: guarda os arquivos básicos
self.addEventListener("install", (evento) => {
  evento.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(ARQUIVOS_INICIAIS)));
  self.skipWaiting();
});

// Ativação: apaga caches de versões antigas
self.addEventListener("activate", (evento) => {
  evento.waitUntil(
    caches.keys().then((nomes) =>
      Promise.all(nomes.filter((n) => n !== CACHE).map((n) => caches.delete(n)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (evento) => {
  const req = evento.request;
  if (req.method !== "GET") return; // formulários (POST) vão direto ao servidor

  // Páginas: sempre busca no servidor; sem internet, mostra a página offline
  if (req.mode === "navigate") {
    evento.respondWith(fetch(req).catch(() => caches.match("/offline")));
    return;
  }

  // Arquivos estáticos: entrega do cache e atualiza em segundo plano
  if (new URL(req.url).pathname.startsWith("/static/")) {
    evento.respondWith(
      caches.open(CACHE).then(async (cache) => {
        const emCache = await cache.match(req);
        const daRede = fetch(req)
          .then((resp) => {
            if (resp.ok) cache.put(req, resp.clone());
            return resp;
          })
          .catch(() => emCache);
        return emCache || daRede;
      })
    );
  }
});

