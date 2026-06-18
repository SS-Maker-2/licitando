// ─── Licitando Extension — Panel Content Script ──────────────────────────
// Runs on our panel page. Bridges panel → extension for "Postular" action.

window.addEventListener('licitando-postular', (e) => {
  chrome.runtime.sendMessage({ type: 'QUEUE_COTIZACION', data: e.detail }, (resp) => {
    if (chrome.runtime.lastError) {
      console.warn('[Licitando Ext] No se pudo comunicar con la extensión:', chrome.runtime.lastError.message);
    }
  });
});
