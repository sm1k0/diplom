(function () {
  // Custom theme editor for /settings/
  const NEO = window.NEO || (window.NEO = {});

  function clamp(n, a, b) { return Math.max(a, Math.min(b, n)); }

  function rgbToHex(rgb) {
    // Accept "rgb(r,g,b)" or "rgba(r,g,b,a)".
    const m = String(rgb || '').match(/rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})/i);
    if (!m) return null;
    const r = clamp(parseInt(m[1], 10), 0, 255);
    const g = clamp(parseInt(m[2], 10), 0, 255);
    const b = clamp(parseInt(m[3], 10), 0, 255);
    const toHex = (x) => x.toString(16).padStart(2, '0');
    return `#${toHex(r)}${toHex(g)}${toHex(b)}`;
  }

  // Read/write CSS vars on :root so they affect the whole app (including gradients).
  const ROOT = document.documentElement;

  function getVar(k) {
    return getComputedStyle(ROOT).getPropertyValue(`--${k}`).trim();
  }

  function setVar(k, v) {
    if (!v) {
      ROOT.style.removeProperty(`--${k}`);
      document.body.style.removeProperty(`--${k}`);
      return;
    }
    ROOT.style.setProperty(`--${k}`, v);
    // Keep body in sync for legacy selectors.
    document.body.style.setProperty(`--${k}`, v);
  }

  function parsePx(v, fallback) {
    const n = parseInt(String(v || '').replace(/px\s*$/, ''), 10);
    return Number.isFinite(n) ? n : fallback;
  }

  function initThemeEditor() {
    const editor = document.getElementById('themeEditor');
    if (!editor) return;

    const hidden = editor.querySelector('input[name="theme_custom"]');
    if (!hidden) return;

    let data = {};
    try {
      data = JSON.parse(hidden.value || '{}') || {};
    } catch (e) {
      data = {};
    }
    if (typeof data !== 'object' || Array.isArray(data)) data = {};

    const allowed = new Set([
      'bg', 'bg2', 'surface', 'stroke', 'stroke2',
      'text', 'muted',
      'primary', 'cyan', 'success', 'warn', 'danger',
      'shadow', 'radius', 'radius2', 'blur',
    ]);

    const inputs = Array.from(editor.querySelectorAll('[data-theme-key]'));
    const readouts = Array.from(editor.querySelectorAll('[data-theme-readout]'));

    function currentValueFor(k) {
      const v = (data && data[k]) ? String(data[k]).trim() : '';
      if (v) return v;
      return getVar(k);
    }

    function fillInputsFromData() {
      inputs.forEach(inp => {
        const k = inp.dataset.themeKey;
        if (!allowed.has(k)) return;
        const cur = currentValueFor(k);
        if (inp.type === 'color') {
          let c = cur;
          if (!c.startsWith('#')) {
            const hex = rgbToHex(c);
            if (hex) c = hex;
          }
          if (c && c.startsWith('#') && (c.length === 4 || c.length === 7 || c.length === 9)) {
            // HTML color input accepts #RRGGBB only.
            if (c.length === 4) {
              c = `#${c[1]}${c[1]}${c[2]}${c[2]}${c[3]}${c[3]}`;
            }
            if (c.length === 9) c = c.slice(0, 7);
            inp.value = c;
          }
          return;
        }

        if (inp.type === 'range') {
          const fallback = parseInt(inp.getAttribute('min') || '0', 10);
          const px = parsePx(cur, fallback);
          inp.value = String(px);
          return;
        }

        inp.value = cur || '';
      });

      readouts.forEach(r => {
        const k = r.dataset.themeReadout;
        const v = currentValueFor(k);
        r.textContent = v || '';
      });
    }

    function serializeAndStore() {
      const out = {};
      Object.keys(data || {}).forEach(k => {
        if (!allowed.has(k)) return;
        const v = String(data[k] || '').trim();
        if (!v) return;
        out[k] = v;
      });
      hidden.value = JSON.stringify(out);
    }

    function applyFromInputs() {
      inputs.forEach(inp => {
        const k = inp.dataset.themeKey;
        if (!allowed.has(k)) return;

        let v = '';
        if (inp.type === 'range') {
          v = `${parseInt(inp.value || '0', 10)}px`;
        } else {
          v = String(inp.value || '').trim();
        }

        if (!v) {
          delete data[k];
          setVar(k, '');
        } else {
          data[k] = v;
          setVar(k, v);
        }

        const ro = editor.querySelector(`[data-theme-readout="${k}"]`);
        if (ro) ro.textContent = v;
      });
      serializeAndStore();
    }

    function applyDataToVars() {
      Object.keys(data || {}).forEach(k => {
        if (!allowed.has(k)) return;
        const v = String(data[k] || '').trim();
        if (v) setVar(k, v);
      });
    }

    function clearOverrides() {
      allowed.forEach(k => {
        delete data[k];
        setVar(k, '');
      });
      serializeAndStore();
      fillInputsFromData();
    }

    function captureFromComputed() {
      const out = {};
      allowed.forEach(k => {
        const v = getVar(k);
        if (v) out[k] = v;
      });
      data = out;
      applyDataToVars();
      serializeAndStore();
      fillInputsFromData();
    }

    // initial
    applyDataToVars();
    fillInputsFromData();
    serializeAndStore();

    inputs.forEach(inp => {
      inp.addEventListener('input', applyFromInputs);
      inp.addEventListener('change', applyFromInputs);
    });

    const resetBtn = document.getElementById('themeResetBtn');
    if (resetBtn) resetBtn.addEventListener('click', () => clearOverrides());
    const fromCurBtn = document.getElementById('themeFromCurrentBtn');
    if (fromCurBtn) fromCurBtn.addEventListener('click', () => captureFromComputed());
  }

  function bootThemeEditor() {
    try { initThemeEditor(); } catch (e) {
      console.error('[theme editor]', e);
      if (NEO.showToast) NEO.showToast(e.message || 'ошибка темы', 'error');
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bootThemeEditor, { once: true });
  } else {
    bootThemeEditor();
  }
})();
