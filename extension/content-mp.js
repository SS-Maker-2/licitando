// ─── Licitando Extension — MP Form Content Script ────────────────────────
// Runs on www.mercadopublico.cl/Portal/Modules/Menu/Menu.aspx

const LICITANDO_URL = 'https://licitando-production.up.railway.app';

(async function () {
  // Esperar que la página cargue
  await new Promise(r => setTimeout(r, 1500));

  // Siempre mostrar el botón flotante en el formulario de cotización
  injectButton();
})();

// ── Botón flotante "Licitando" ─────────────────────────────────────────────
function injectButton() {
  if (document.getElementById('licitando-btn')) return;

  const btn = document.createElement('div');
  btn.id = 'licitando-btn';
  btn.innerHTML = '⚡ Licitando';
  btn.style.cssText = `
    position: fixed; bottom: 24px; right: 24px; z-index: 99999;
    background: #2563eb; color: #fff; padding: 12px 20px;
    border-radius: 50px; font-family: -apple-system, sans-serif;
    font-size: 14px; font-weight: 700; cursor: pointer;
    box-shadow: 0 4px 20px rgba(37,99,235,0.5);
    transition: transform 0.15s;
  `;
  btn.onmouseenter = () => btn.style.transform = 'scale(1.05)';
  btn.onmouseleave = () => btn.style.transform = 'scale(1)';
  btn.onclick = () => abrirSidebar();
  document.body.appendChild(btn);
}

// ── Sidebar principal ──────────────────────────────────────────────────────
async function abrirSidebar() {
  if (document.getElementById('licitando-sidebar')) return;

  showSidebar({ loading: true });

  // Obtener token desde background
  const { token } = await chrome.runtime.sendMessage({ type: 'getExtToken' });
  if (!token) {
    showSidebar({ error: 'No estás conectado al panel Licitando. Inicia sesión primero.' });
    return;
  }

  // Intentar obtener cotización pendiente del backend
  try {
    const resp = await fetch(`${LICITANDO_URL}/api/extension/queue`, {
      headers: { 'X-Ext-Token': token }
    });
    const data = await resp.json();
    if (data.cotizacion) {
      showSidebar({ cotizacion: data.cotizacion });
    } else {
      showSidebar({ empty: true });
    }
  } catch (e) {
    showSidebar({ error: 'Error conectando con el panel: ' + e.message });
  }
}

// ── Render del sidebar ─────────────────────────────────────────────────────
function showSidebar({ loading, cotizacion, error, empty }) {
  const existing = document.getElementById('licitando-sidebar');
  if (existing) existing.remove();

  injectStyles();

  const sidebar = document.createElement('div');
  sidebar.id = 'licitando-sidebar';

  let body = '';
  if (loading) {
    body = '<div class="lct-loading">Cargando cotización...</div>';
  } else if (error) {
    body = `<div class="lct-error">${error}</div>`;
  } else if (empty) {
    body = `<div class="lct-empty">
      No hay cotización pendiente.<br>
      Abre una licitación en tu panel, llena los precios y haz clic en <b>"Postular en Mercado Público"</b>.
    </div>`;
  } else if (cotizacion) {
    const items = (cotizacion.items || []);
    body = `
      <div class="lct-org">${cotizacion.municipalidad || ''}</div>
      <div class="lct-cod">${cotizacion.codigo || ''}</div>
      <div class="lct-items">
        ${items.map((it, i) => `
          <div class="lct-item">
            <span class="lct-item-n">${i + 1}. ${(it.nombre || '').slice(0, 45)}</span>
            <span class="lct-item-p">$${Number(it.precio_unitario || 0).toLocaleString('es-CL')}</span>
          </div>
        `).join('')}
      </div>
      <button class="lct-fill-btn" id="lct-fill">✦ Rellenar precios</button>
      <div class="lct-status" id="lct-status"></div>
    `;
  }

  sidebar.innerHTML = `
    <div class="lct-header">
      <span class="lct-logo">⚡ Licitando</span>
      <button class="lct-close" id="lct-close">✕</button>
    </div>
    <div class="lct-body">${body}</div>
  `;

  document.body.appendChild(sidebar);

  document.getElementById('lct-close').onclick = () => sidebar.remove();

  if (cotizacion) {
    document.getElementById('lct-fill').onclick = () => {
      const filled = fillForm(cotizacion);
      const st = document.getElementById('lct-status');
      if (filled > 0) {
        st.textContent = `✓ ${filled} precio(s) rellenados. Revisa y envía.`;
        st.style.color = '#16a34a';
      } else {
        st.textContent = 'No se encontraron campos de precio. Intenta rellenarlos manualmente.';
        st.style.color = '#dc2626';
      }
    };
  }
}

// ── Rellenar el formulario ─────────────────────────────────────────────────
function fillForm(cotizacion) {
  // Buscar inputs de precio con múltiples estrategias
  const allInputs = [...document.querySelectorAll('input[type="text"], input:not([type])')];

  // Filtrar los que están cerca de una etiqueta "Valor unitario" o "precio"
  const priceInputs = allInputs.filter(inp => {
    const id = (inp.id || '').toLowerCase();
    const name = (inp.name || '').toLowerCase();
    const nearby = inp.closest('td, div, span')?.textContent?.toLowerCase() || '';
    return id.includes('precio') || id.includes('valor') || id.includes('unitario')
        || name.includes('precio') || name.includes('valor')
        || nearby.includes('valor unitario');
  });

  // Si no encontramos por label, tomar todos los inputs numéricos vacíos en la tabla
  const targets = priceInputs.length > 0
    ? priceInputs
    : allInputs.filter(inp => {
        const cell = inp.closest('td');
        return cell && inp.value === '';
      });

  let filled = 0;
  (cotizacion.items || []).forEach((item, i) => {
    if (!targets[i]) return;
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
    setter.call(targets[i], item.precio_unitario || '');
    targets[i].dispatchEvent(new Event('input',  { bubbles: true }));
    targets[i].dispatchEvent(new Event('change', { bubbles: true }));
    filled++;
  });

  return filled;
}

// ── Estilos ────────────────────────────────────────────────────────────────
function injectStyles() {
  if (document.getElementById('lct-styles')) return;
  const s = document.createElement('style');
  s.id = 'lct-styles';
  s.textContent = `
    #licitando-sidebar {
      position: fixed; top: 60px; right: 16px; z-index: 99998;
      width: 290px; background: #fff; border: 2px solid #2563eb;
      border-radius: 12px; box-shadow: 0 8px 32px rgba(0,0,0,0.2);
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
      font-size: 13px; color: #1e293b;
    }
    .lct-header {
      background: #2563eb; color: #fff; padding: 10px 14px;
      border-radius: 10px 10px 0 0;
      display: flex; justify-content: space-between; align-items: center;
    }
    .lct-logo { font-weight: 700; font-size: 14px; }
    .lct-close { background: none; border: none; color: #fff; cursor: pointer; font-size: 16px; }
    .lct-body { padding: 14px; }
    .lct-org { font-weight: 600; margin-bottom: 2px; }
    .lct-cod { color: #64748b; font-size: 11px; margin-bottom: 10px; }
    .lct-items { max-height: 200px; overflow-y: auto; margin-bottom: 12px; }
    .lct-item { display: flex; justify-content: space-between; padding: 4px 0; border-bottom: 1px solid #f1f5f9; }
    .lct-item-n { flex: 1; margin-right: 8px; color: #334155; }
    .lct-item-p { color: #16a34a; font-weight: 600; white-space: nowrap; }
    .lct-fill-btn {
      width: 100%; padding: 10px; background: #2563eb; color: #fff;
      border: none; border-radius: 8px; cursor: pointer; font-weight: 600; font-size: 13px;
    }
    .lct-fill-btn:hover { background: #1d4ed8; }
    .lct-status { margin-top: 8px; font-size: 12px; text-align: center; }
    .lct-loading, .lct-empty, .lct-error { padding: 8px 0; font-size: 12px; color: #64748b; line-height: 1.5; }
    .lct-error { color: #dc2626; }
  `;
  document.head.appendChild(s);
}
