// ─── Licitando Extension — Background Service Worker ───────────────────────
// Mirrors Licitalab's architecture: reads cookies, bridges panel ↔ MP form

const MP_URL = 'https://www.mercadopublico.cl';

async function getLicitandoUrl() {
  const r = await chrome.storage.local.get(['licitando_url']);
  return r.licitando_url || '';
}

async function getExtToken() {
  const url = await getLicitandoUrl();
  if (!url) return null;
  try {
    const cookie = await chrome.cookies.get({ name: 'licitando_ext', url });
    return cookie?.value || null;
  } catch { return null; }
}

async function getMpCookies() {
  try {
    const sql  = await chrome.cookies.get({ name: 'SQLAUTHCOOKIE',   url: MP_URL });
    const asp  = await chrome.cookies.get({ name: 'ASP.NET_SessionId', url: MP_URL });
    return { sqlAuthCookie: sql?.value || null, aspSession: asp?.value || null };
  } catch { return { sqlAuthCookie: null, aspSession: null }; }
}

// ── On MP navigation: capture session cookies ──────────────────────────────
chrome.webNavigation.onCommitted.addListener(async () => {
  const mp = await getMpCookies();
  chrome.storage.session.set(mp);
}, { url: [{ hostContains: 'mercadopublico.cl' }] });

// ── On our panel navigation: capture ext token ─────────────────────────────
chrome.webNavigation.onCommitted.addListener(async () => {
  const token = await getExtToken();
  if (token) chrome.storage.session.set({ extToken: token });
}, { url: [{ hostContains: 'railway.app' }] });

// ── Cookie change listener (same as Licitalab) ─────────────────────────────
chrome.cookies.onChanged.addListener(async (e) => {
  const { cookie } = e;
  if (cookie.name === 'licitando_ext') {
    chrome.storage.session.set({ extToken: cookie.value || null });
  }
  if (cookie.name === 'SQLAUTHCOOKIE' && cookie.domain.includes('mercadopublico')) {
    chrome.storage.session.set({ sqlAuthCookie: cookie.value || null });
  }
  if (cookie.name === 'ASP.NET_SessionId' && cookie.domain.includes('mercadopublico')) {
    chrome.storage.session.set({ aspSession: cookie.value || null });
  }
});

// ── Message handler ────────────────────────────────────────────────────────
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {

  if (msg.type === 'areWeLogged') {
    (async () => {
      const token = await getExtToken();
      const { sqlAuthCookie, aspSession } = await getMpCookies();
      sendResponse({
        licitandoLogged: token ? 'LOGGED_IN' : 'LOGGED_OUT',
        mpLogged: (sqlAuthCookie && aspSession) ? 'LOGGED_IN' : 'LOGGED_OUT',
      });
    })();
    return true;
  }

  if (msg.type === 'getExtToken') {
    getExtToken().then(token => sendResponse({ token }));
    return true;
  }

  if (msg.type === 'getLicitandoUrl') {
    getLicitandoUrl().then(url => sendResponse({ url }));
    return true;
  }

  if (msg.type === 'setLicitandoUrl') {
    chrome.storage.local.set({ licitando_url: msg.url });
    sendResponse({ ok: true });
    return true;
  }

  // Panel content script → queue cotización for MP form
  if (msg.type === 'QUEUE_COTIZACION') {
    chrome.storage.session.set({ pendingCotizacion: msg.data });
    // Open the licitación on MP so user can navigate to the form
    const mpFormUrl = msg.data.mp_url || MP_URL;
    chrome.tabs.create({ url: mpFormUrl });
    sendResponse({ ok: true });
    return true;
  }

  // MP content script → get pending cotización
  if (msg.type === 'GET_PENDING') {
    chrome.storage.session.get(['pendingCotizacion'], (r) => {
      sendResponse({ cotizacion: r.pendingCotizacion || null });
      if (r.pendingCotizacion) {
        chrome.storage.session.remove('pendingCotizacion');
      }
    });
    return true;
  }
});
