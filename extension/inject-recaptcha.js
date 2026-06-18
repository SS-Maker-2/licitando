(function tryRecaptcha() {
  if (typeof grecaptcha === 'undefined' || !grecaptcha.enterprise) {
    return setTimeout(tryRecaptcha, 500);
  }
  grecaptcha.enterprise.ready(function () {
    var delay = Math.floor(Math.random() * 1800) + 1200;
    setTimeout(function () {
      grecaptcha.enterprise
        .execute('6Leo-DQqAAAAAFWXFAFCDxyoS5M_8CVGipe8qox-', { action: 'newQuote' })
        .then(function (token) {
          window.postMessage({ type: 'LICITANDO_RECAPTCHA_TOKEN', token: token }, '*');
        })
        .catch(function (err) {
          console.error('[Licitando] reCAPTCHA error:', err);
        });
    }, delay);
  });
})();
