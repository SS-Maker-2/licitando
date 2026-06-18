// ─── Licitando Extension — Panel Content Script ──────────────────────────
// Runs on our panel page. Bridges panel ↔ extension via postMessage.

window.addEventListener('message', async (event) => {
  if (event.source !== window || !event.data?.type) return;

  // Panel pide Bearer token de MP
  if (event.data.type === 'LICITANDO_GET_MP_TOKEN') {
    try {
      const r = await chrome.runtime.sendMessage({ type: 'getMpToken' });
      window.postMessage({ type: 'LICITANDO_MP_TOKEN', token: r?.token || null }, '*');
    } catch {
      window.postMessage({ type: 'LICITANDO_MP_TOKEN', token: null }, '*');
    }
  }

  // Panel pide cookies de sesión de MP
  if (event.data.type === 'LICITANDO_GET_MP_COOKIES') {
    try {
      const r = await chrome.runtime.sendMessage({ type: 'getMpCookies' });
      window.postMessage({ type: 'LICITANDO_MP_COOKIES', sqlAuthCookie: r?.sqlAuthCookie || null, aspSession: r?.aspSession || null }, '*');
    } catch {
      window.postMessage({ type: 'LICITANDO_MP_COOKIES', sqlAuthCookie: null, aspSession: null }, '*');
    }
  }

  // Panel pide token reCAPTCHA (abre popup invisible de MP)
  if (event.data.type === 'LICITANDO_GET_RECAPTCHA') {
    try {
      const r = await chrome.runtime.sendMessage({ type: 'GET_RECAPTCHA_TOKEN', url: event.data.url });
      window.postMessage({ type: 'LICITANDO_RECAPTCHA_READY', token: r?.token || null }, '*');
    } catch {
      window.postMessage({ type: 'LICITANDO_RECAPTCHA_READY', token: null }, '*');
    }
  }
});
