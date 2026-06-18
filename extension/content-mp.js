// ─── Licitando Extension — MP Form Content Script ────────────────────────
// Runs on www.mercadopublico.cl/Portal/Modules/Menu/Menu.aspx
// Waits for the quote form, fetches pending cotización, fills fields.

(async function () {
  await waitForForm();

  const { cotizacion } = await chrome.runtime.sendMessage({ type: 'GET_PENDING' });
  if (!cotizacion) return;

  injectSidebar(cotizacion);
})();

// ── Wait until price inputs exist ──────────────────────────────────────────
function waitForForm() {
  return new Promise((resolve) => {
    const check = () => {
      const inputs = getPriceInputs();
      if (inputs.length > 0) return resolve();
      setTimeout(check, 500);
    };
    check();
  });
}

// ── Find price inputs (Valor unitario per item) ────────────────────────────
function getPriceInputs() {
  // ASP.NET WebForms generates IDs like ...txtValorUnitario or similar
  // Use multiple selectors to be resilient
  return [
    ...document.querySelectorAll('input[id*="ValorUnitario"]'),
    ...document.querySelectorAll('input[id*="Unitario"]'),
    ...document.querySelectorAll('input[id*="Precio"]'),
    ...document.querySelectorAll('input[id*="precio"]'),
  ].filter((el, i, arr) => arr.indexOf(el) === i); // dedupe
}

function getDetalleInput() {
  return (
    document.querySelector('textarea[id*="Detalle"]') ||
    document.querySelector('textarea[id*="detalle"]') ||
    document.querySelector('input[id*="Detalle"]')
  );
}

function getFechaVigencia() {
  return (
    document.querySelector('input[id*="Vigencia"]') ||
    document.querySelector('input[id*="vigencia"]') ||
    document.querySelector('input[id*="FechaV"]')
  );
}

// ── Fill the form ──────────────────────────────────────────────────────────
function fillForm(cotizacion) {
  const priceInputs = getPriceInputs();
  let filled = 0;

  (cotizacion.items || []).forEach((item, i) => {
    if (!priceInputs[i]) return;
    const input = priceInputs[i];
    const nativeInputValueSetter = Object.getOwnPropertyDescriptor(
      window.HTMLInputElement.prototype, 'value'
    ).set;
    nativeInputValueSetter.call(input, item.precio_unitario || '');
    input.dispatchEvent(new Event('input',  { bubbles: true }));
    input.dispatchEvent(new Event('change', { bubbles: true }));
    filled++;
  });

  const detalleEl = getDetalleInput();
  if (detalleEl && cotizacion.detalle) {
    detalleEl.value = cotizacion.detalle;
    detalleEl.dispatchEvent(new Event('input', { bubbles: true }));
  }

  const fechaEl = getFechaVigencia();
  if (fechaEl && cotizacion.fecha_vigencia) {
    fechaEl.value = cotizacion.fecha_vigencia;
    fechaEl.dispatchEvent(new Event('change', { bubbles: true }));
  }

  return filled;
}

// ── Sidebar UI injected into the MP page ───────────────────────────────────
function injectSidebar(cotizacion) {
  const sidebar = document.createElement('div');
  sidebar.id = 'licitando-ext-sidebar';
  sidebar.innerHTML = `
    <div id="lct-header">
      <span id="lct-logo">⚡ Licitando</span>
      <button id="lct-close">✕</button>
    </div>
    <div id="lct-body">
      <div id="lct-title">${cotizacion.municipalidad || 'Cotización'}</div>
      <div id="lct-codigo">${cotizacion.codigo || ''}</div>
      <div id="lct-items">
        ${(cotizacion.items || []).map((it, i) =>
          `<div class="lct-item">
            <span class="lct-item-n">${i + 1}. ${(it.nombre || '').slice(0, 40)}</span>
            <span class="lct-item-p">$${Number(it.precio_unitario || 0).toLocaleString('es-CL')}</span>
          </div>`
        ).join('')}
      </div>
      <button id="lct-fill-btn">✦ Rellenar formulario</button>
      <div id="lct-status"></div>
    </div>
  `;

  const style = document.createElement('style');
  style.textContent = `
    #licitando-ext-sidebar {
      position: fixed; top: 80px; right: 16px; z-index: 99999;
      width: 280px; background: #fff; border: 2px solid #2563eb;
      border-radius: 12px; box-shadow: 0 8px 32px rgba(0,0,0,0.18);
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
      font-size: 13px; color: #1e293b;
    }
    #lct-header {
      background: #2563eb; color: #fff; padding: 10px 14px;
      border-radius: 10px 10px 0 0; display: flex;
      justify-content: space-between; align-items: center;
    }
    #lct-logo { font-weight: 700; font-size: 14px; }
    #lct-close {
      background: none; border: none; color: #fff;
      cursor: pointer; font-size: 16px; line-height: 1;
    }
    #lct-body { padding: 14px; }
    #lct-title { font-weight: 600; margin-bottom: 2px; }
    #lct-codigo { color: #64748b; font-size: 11px; margin-bottom: 10px; }
    #lct-items { max-height: 200px; overflow-y: auto; margin-bottom: 12px; }
    .lct-item {
      display: flex; justify-content: space-between;
      padding: 4px 0; border-bottom: 1px solid #f1f5f9;
    }
    .lct-item-n { color: #334155; flex: 1; margin-right: 8px; }
    .lct-item-p { color: #16a34a; font-weight: 600; white-space: nowrap; }
    #lct-fill-btn {
      width: 100%; padding: 10px; background: #2563eb; color: #fff;
      border: none; border-radius: 8px; cursor: pointer;
      font-weight: 600; font-size: 13px;
    }
    #lct-fill-btn:hover { background: #1d4ed8; }
    #lct-status { margin-top: 8px; text-align: center; font-size: 12px; }
    #lct-status.ok { color: #16a34a; }
    #lct-status.err { color: #dc2626; }
  `;

  document.head.appendChild(style);
  document.body.appendChild(sidebar);

  document.getElementById('lct-close').onclick = () => sidebar.remove();

  document.getElementById('lct-fill-btn').onclick = () => {
    const filled = fillForm(cotizacion);
    const status = document.getElementById('lct-status');
    if (filled > 0) {
      status.textContent = `✓ ${filled} precio(s) rellenados. Revisa y envía.`;
      status.className = 'ok';
    } else {
      status.textContent = 'No se encontraron campos de precio. ¿Estás en el formulario correcto?';
      status.className = 'err';
    }
  };
}
