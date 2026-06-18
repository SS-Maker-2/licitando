// ─── Licitando Extension — Popup ──────────────────────────────────────────

async function init() {
  // Load saved URL
  const { licitando_url } = await chrome.storage.local.get(['licitando_url']);
  const urlInput = document.getElementById('url-input');
  if (licitando_url) urlInput.value = licitando_url;

  // Check login status
  try {
    const status = await chrome.runtime.sendMessage({ type: 'areWeLogged' });
    setStatus('licitando', status.licitandoLogged === 'LOGGED_IN');
    setStatus('mp', status.mpLogged === 'LOGGED_IN');
    document.getElementById('mp-hint').style.display =
      status.mpLogged !== 'LOGGED_IN' ? 'block' : 'none';
  } catch (e) {
    setStatus('licitando', false);
    setStatus('mp', false);
  }

  // Save URL
  document.getElementById('url-save').onclick = async () => {
    const url = urlInput.value.trim().replace(/\/$/, '');
    if (!url) return;
    await chrome.storage.local.set({ licitando_url: url });
    const msg = document.getElementById('url-msg');
    msg.textContent = '✓ Guardado';
    msg.className = 'small-msg ok';
    setTimeout(() => { msg.textContent = ''; msg.className = 'small-msg'; }, 2000);
  };
}

function setStatus(which, isOk) {
  const dot = document.getElementById('dot-' + which);
  const txt = document.getElementById('st-' + which);
  dot.className = 'dot ' + (isOk ? 'ok' : 'err');
  txt.textContent = isOk ? 'Conectado' : 'Sin sesión';
  txt.style.color = isOk ? '#16a34a' : '#ef4444';
}

init();
