(function () {
  // Neo UI loader (keeps /static/siteui/js/neo.js URL stable)
  // Loads split modules sequentially to preserve dependencies.

  const cur = (document.currentScript && document.currentScript.src) ? document.currentScript.src : '';
  const urlNoQuery = cur ? cur.split('?')[0] : '';
  const q = cur.includes('?') ? cur.substring(cur.indexOf('?')) : '';

  // If STATIC_URL changes (reverse proxy, different prefix) we still resolve correctly.
  const base = urlNoQuery ? urlNoQuery.replace(/neo\.js$/, 'neo/') : '/static/siteui/js/neo/';

  const files = [
    '00_core.js',
    '05_ui.js',
    '06_cmdk.js',
    '07_notifications.js',
    '08_combobox.js',
    '09_theme_custom.js',
    '10_messages.js',
    '20_pages.js',
    '99_boot.js',
  ];

  function loadScript(src) {
    return new Promise((resolve, reject) => {
      const s = document.createElement('script');
      s.src = src;
      s.async = false;
      s.onload = () => resolve();
      s.onerror = () => reject(new Error('failed to load: ' + src));
      document.head.appendChild(s);
    });
  }

  (async () => {
    for (const f of files) {
      await loadScript(base + f + q);
    }
  })().catch((err) => {
    console.error('[neo loader]', err);
  });
})();