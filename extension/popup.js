// ─── Licitando Extension — Popup ──────────────────────────────────────────

async function init() {
  try {
    const status = await chrome.runtime.sendMessage({ type: 'areWeLogged' });
    setStatus('licitando', status.licitandoLogged === 'LOGGED_IN');
    setStatus('mp',        status.mpLogged        === 'LOGGED_IN');

    document.getElementById('mp-hint').style.display =
      status.mpLogged !== 'LOGGED_IN' ? 'block' : 'none';
    document.getElementById('licitando-hint').style.display =
      status.licitandoLogged !== 'LOGGED_IN' ? 'block' : 'none';
  } catch {
    setStatus('licitando', false);
    setStatus('mp', false);
  }
}

function setStatus(which, isOk) {
  const dot = document.getElementById('dot-' + which);
  const txt = document.getElementById('st-'  + which);
  dot.className      = 'dot ' + (isOk ? 'ok' : 'err');
  txt.textContent    = isOk ? 'Conectado' : 'Sin sesión';
  txt.style.color    = isOk ? '#16a34a'   : '#ef4444';
}

init();
