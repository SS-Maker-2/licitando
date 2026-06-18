// ─── Licitando Extension — reCAPTCHA extractor ────────────────────────────
// Corre en páginas de MP abiertas como popup invisible para obtener el token.

window.addEventListener('message', function (event) {
  if (event.source === window && event.data && event.data.type === 'LICITANDO_RECAPTCHA_TOKEN') {
    chrome.runtime.sendMessage({ type: 'RECAPTCHA_TOKEN_READY', token: event.data.token });
  }
});

// Inyectar script en el mundo de la página para acceder a grecaptcha
var s = document.createElement('script');
s.src = chrome.runtime.getURL('inject-recaptcha.js');
s.async = true;
document.documentElement.appendChild(s);
