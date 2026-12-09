// Registra o service worker (necessário para instalar o app)
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch((erro) =>
      console.error("Falha ao registrar o service worker:", erro)
    );
  });
}

