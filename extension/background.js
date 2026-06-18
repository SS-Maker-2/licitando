// ─── Licitando Extension — Background Service Worker ───────────────────────

const LICITANDO_URL = 'https://licitando-production.up.railway.app';
const MP_URL        = 'https://www.mercadopublico.cl';
const MP_API_URLS   = [
  'https://servicios-compra-agil.mercadopublico.cl/*',
  'https://servicios-prd.mercadopublico.cl/*',
  'https://servicios-escritorio.mercadopublico.cl/*',
];

// ── Capturar Bearer token de Keycloak interceptando requests de MP ─────────
chrome.webRequest.onBeforeSendHeaders.addListener(
  (details) => {
    const auth = (details.requestHeaders || []).find(
      h => h.name.toLowerCase() === 'authorization'
    );
    if (auth?.value?.startsWith('Bearer ')) {
      const bearerToken = auth.value;
      chrome.storage.session.set({ mpBearerToken: bearerToken });
      sendMpTokenToBackend(bearerToken);
    }
  },
  { urls: MP_API_URLS },
  ['requestHeaders', 'extraHeaders']
);

async function sendMpTokenToBackend(bearerToken) {
  try {
    const extToken = await getExtToken();
    if (!extToken) return;
    await fetch(`${LICITANDO_URL}/api/extension/mp-token`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Ext-Token': extToken },
      body: JSON.stringify({ token: bearerToken }),
    });
  } catch { /* silencioso */ }
}

// ── Cookies de sesión (sistema legacy, puede servir de respaldo) ───────────
async function getExtToken() {
  try {
    const c = await chrome.cookies.get({ name: 'licitando_ext', url: LICITANDO_URL });
    return c?.value || null;
  } catch { return null; }
}

async function getMpCookies() {
  try {
    const sql = await chrome.cookies.get({ name: 'SQLAUTHCOOKIE',    url: MP_URL });
    const asp = await chrome.cookies.get({ name: 'ASP.NET_SessionId', url: MP_URL });
    return { sqlAuthCookie: sql?.value || null, aspSession: asp?.value || null };
  } catch { return { sqlAuthCookie: null, aspSession: null }; }
}

// ── Check login status ─────────────────────────────────────────────────────
async function areWeLogged() {
  const token  = await getExtToken();
  const { sqlAuthCookie, aspSession } = await getMpCookies();
  const { mpBearerToken } = await chrome.storage.session.get(['mpBearerToken']);
  return {
    licitandoLogged: token ? 'LOGGED_IN' : 'LOGGED_OUT',
    mpLogged: (sqlAuthCookie && aspSession) || mpBearerToken ? 'LOGGED_IN' : 'LOGGED_OUT',
    mpBearerToken: mpBearerToken || null,
  };
}

// ── On MP navigation: capture session cookies ──────────────────────────────
chrome.webNavigation.onCommitted.addListener(async () => {
  const mp = await getMpCookies();
  chrome.storage.session.set(mp);
}, { url: [{ hostContains: 'mercadopublico.cl' }] });

// ── On Licitando navigation: capture ext token ─────────────────────────────
chrome.webNavigation.onCommitted.addListener(async () => {
  const token = await getExtToken();
  if (token) chrome.storage.session.set({ extToken: token });
}, { url: [{ hostEquals: 'licitando-production.up.railway.app' }] });

// ── Cookie change listener ─────────────────────────────────────────────────
chrome.cookies.onChanged.addListener(async ({ cookie }) => {
  if (cookie.name === 'licitando_ext' && cookie.domain.includes('railway.app'))
    chrome.storage.session.set({ extToken: cookie.value || null });
  if (cookie.name === 'SQLAUTHCOOKIE' && cookie.domain.includes('mercadopublico'))
    chrome.storage.session.set({ sqlAuthCookie: cookie.value || null });
  if (cookie.name === 'ASP.NET_SessionId' && cookie.domain.includes('mercadopublico'))
    chrome.storage.session.set({ aspSession: cookie.value || null });
});

// ── Message handler ────────────────────────────────────────────────────────
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {

  if (msg.type === 'areWeLogged') {
    areWeLogged().then(sendResponse);
    return true;
  }

  if (msg.type === 'getExtToken') {
    getExtToken().then(token => sendResponse({ token }));
    return true;
  }

  if (msg.type === 'getMpToken') {
    chrome.storage.session.get(['mpBearerToken'], r =>
      sendResponse({ token: r.mpBearerToken || null })
    );
    return true;
  }

  // Panel → encolar cotización y abrir MP
  if (msg.type === 'QUEUE_COTIZACION') {
    chrome.storage.session.set({ pendingCotizacion: msg.data });
    chrome.tabs.create({ url: MP_URL });
    sendResponse({ ok: true });
    return true;
  }

  // Content script MP → consumir cotización pendiente
  if (msg.type === 'GET_PENDING') {
    chrome.storage.session.get(['pendingCotizacion'], (r) => {
      sendResponse({ cotizacion: r.pendingCotizacion || null });
      if (r.pendingCotizacion) chrome.storage.session.remove('pendingCotizacion');
    });
    return true;
  }
});
