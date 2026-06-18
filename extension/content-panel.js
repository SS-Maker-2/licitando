// ─── Licitando Extension — Panel Content Script ──────────────────────────
// Runs on our panel page. Bridges panel ↔ extension via postMessage.

// Panel pide el MP token → content script lo obtiene del background y responde
window.addEventListener('message', async (event) => {
  if (event.source !== window || event.data?.type !== 'LICITANDO_GET_MP_TOKEN') return;
  try {
    const r = await chrome.runtime.sendMessage({ type: 'getMpToken' });
    window.postMessage({ type: 'LICITANDO_MP_TOKEN', token: r?.token || null }, '*');
  } catch {
    window.postMessage({ type: 'LICITANDO_MP_TOKEN', token: null }, '*');
  }
});
