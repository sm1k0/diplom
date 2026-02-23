(function () {
  const NEO = window.NEO || (window.NEO = {});
  // =========================================================
  // Neo UI SPA helpers (Django templates as shells + DRF fetch)
  // - Works with session auth (credentials: same-origin)
  // - CSRF for write operations
  // - Defensive: missing elements -> no-op
  // =========================================================

  // -----------------------------
  // i18n (UI strings rendered by JS)
  // -----------------------------
  const LANG = (document.documentElement.lang || 'ru').toLowerCase().startsWith('ru') ? 'ru' : 'en';
  const I18N = {
    ru: {
      open: 'открыть',
      task: 'задача',
      project: 'проект',
      created: 'создано',
      error: 'ошибка',
      saved: 'сохранено',
      required_title: 'введите заголовок',
      task_created: 'задача создана',
      template_applied: 'шаблон применён',
      dash_tasks: 'задач',
      dash_done: 'выполнено',
      dash_overdue: 'просрочено',
      dash_assigned: 'мне назначено'
    },
    en: {
      open: 'open',
      task: 'task',
      project: 'project',
      created: 'created',
      error: 'error',
      saved: 'saved',
      required_title: 'enter title',
      task_created: 'task created',
      template_applied: 'template applied',
      dash_tasks: 'tasks',
      dash_done: 'done',
      dash_overdue: 'overdue',
      dash_assigned: 'assigned to me'
    }
  };
  function t(key) { return (I18N[LANG] && I18N[LANG][key]) || key; }

  // -----------------------------
  // Helpers
  // -----------------------------
  function getCookie(name) {
    const value = `; ${document.cookie}`;
    const parts = value.split(`; ${name}=`);
    if (parts.length === 2) return parts.pop().split(';').shift();
    return null;
  }

  const GET_CACHE_TTL_MS = 1200;
  const __getInFlight = new Map();
  const __getCache = new Map();

  function __cacheKey(url, opts) {
    const method = String(opts && opts.method ? opts.method : 'GET').toUpperCase();
    return `${method}:${String(url || '')}`;
  }

  function __invalidateGetCache() {
    __getCache.clear();
  }

  async function apiFetch(url, options = {}) {
    const opts = { ...options };
    opts.credentials = 'same-origin';
    opts.headers = {
      'Accept': 'application/json',
      ...(opts.headers || {}),
    };
    if (!opts.method) opts.method = 'GET';

    const method = String(opts.method).toUpperCase();
    const cacheKey = __cacheKey(url, opts);
    const skipCache = !!opts.no_cache;

    if (method === 'GET' && !skipCache) {
      const cached = __getCache.get(cacheKey);
      const now = Date.now();
      if (cached && (now - cached.ts) <= GET_CACHE_TTL_MS) {
        return cached.data;
      }
      if (__getInFlight.has(cacheKey)) {
        return __getInFlight.get(cacheKey);
      }
    }

    if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
      const csrf = getCookie('csrftoken');
      if (csrf) opts.headers['X-CSRFToken'] = csrf;
      if (opts.body && !(opts.body instanceof FormData) && !opts.headers['Content-Type']) {
        opts.headers['Content-Type'] = 'application/json';
      }
    }

    const runner = (async () => {
      const res = await fetch(url, opts);
      const ct = res.headers.get('content-type') || '';
      const data = ct.includes('application/json')
        ? await res.json().catch(() => null)
        : await res.text().catch(() => null);

      if (!res.ok) {
        let msg = `HTTP ${res.status}`;
        if (typeof data === 'string') {
          const s = data.trim();
          if (s) msg = s;
        } else if (data) {
          if (data.detail) {
            msg = Array.isArray(data.detail) ? data.detail.join(', ') : String(data.detail);
          } else if (data.error) {
            msg = String(data.error);
          } else if (typeof data === 'object') {
            const entries = Object.entries(data);
            if (entries.length) {
              const [k, v] = entries[0];
              if (Array.isArray(v) && v.length) msg = `${k}: ${String(v[0])}`;
              else msg = `${k}: ${String(v)}`;
            }
          }
        }
        const err = new Error(msg);
        err.status = res.status;
        err.data = data;
        throw err;
      }
      return data;
    })();

    if (method === 'GET' && !skipCache) {
      __getInFlight.set(cacheKey, runner);
      try {
        const data = await runner;
        __getCache.set(cacheKey, { ts: Date.now(), data });
        return data;
      } finally {
        __getInFlight.delete(cacheKey);
      }
    }

    const data = await runner;
    if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
      __invalidateGetCache();
    }
    return data;
  }

  // -----------------------------
  // Pagination helpers
  // -----------------------------
  function unwrapPaged(data) {
    // DRF PageNumberPagination shape: { count, next, previous, results }
    if (data && typeof data === 'object' && Array.isArray(data.results)) {
      return {
        paginated: true,
        items: data.results,
        count: typeof data.count === 'number' ? data.count : data.results.length,
        next: data.next || null,
        previous: data.previous || null,
        raw: data,
      };
    }
    if (Array.isArray(data)) {
      return {
        paginated: false,
        items: data,
        count: data.length,
        next: null,
        previous: null,
        raw: data,
      };
    }
    return { paginated: false, items: [], count: 0, next: null, previous: null, raw: data };
  }

  async function apiFetchList(url, options = {}) {
    const data = await apiFetch(url, options);
    return unwrapPaged(data).items;
  }

  async function apiFetchPaged(url, params = {}, options = {}) {
    const u = new URL(url, window.location.origin);
    if (params && params.page != null) u.searchParams.set('page', String(params.page));
    if (params && params.page_size != null) u.searchParams.set('page_size', String(params.page_size));
    const data = await apiFetch(u.pathname + u.search, options);
    const un = unwrapPaged(data);
    return { ...un, page: Number(params.page || 1), page_size: Number(params.page_size || 0) || null };
  }


// -----------------------------
// File download helpers (blob)
// -----------------------------
function normalizeExportFormat(fmt) {
  const x = String(fmt || 'docx').toLowerCase().trim().replace(/^\./, '');
  const map = { dock: 'docx', doc: 'docx', word: 'docx', msword: 'docx', excel: 'xlsx', xls: 'xlsx' };
  return map[x] || x;
}

function buildReportExportUrls(queryLike = '') {
  let qs = '';
  if (queryLike instanceof URLSearchParams) {
    qs = queryLike.toString();
  } else if (typeof queryLike === 'string') {
    qs = queryLike.replace(/^\?/, '');
  } else if (queryLike && typeof queryLike === 'object') {
    const p = new URLSearchParams();
    Object.entries(queryLike).forEach(([k, v]) => {
      if (v === undefined || v === null || v === '') return;
      p.set(k, String(v));
    });
    qs = p.toString();
  }
  const suffix = qs ? `?${qs}` : '';
  return [
    `/api/files/reports/export/${suffix}`,
    `/api/files/reports/export${suffix}`,
    `/api/reports/export/${suffix}`,
    `/api/reports/export${suffix}`,
  ];
}

function _withAltSlash(url) {
  try {
    const u = new URL(url, window.location.origin);
    if (u.pathname.endsWith('/')) {
      u.pathname = u.pathname.replace(/\/+$/, '');
    } else {
      u.pathname = `${u.pathname}/`;
    }
    return u.pathname + u.search;
  } catch (_) {
    return null;
  }
}

function _downloadCandidates(urlOrUrls) {
  const src = Array.isArray(urlOrUrls) ? urlOrUrls : [urlOrUrls];
  const out = [];
  const seen = new Set();
  for (const one of src) {
    const url = String(one || '').trim();
    if (!url || seen.has(url)) continue;
    seen.add(url);
    out.push(url);
    const alt = _withAltSlash(url);
    if (alt && !seen.has(alt)) {
      seen.add(alt);
      out.push(alt);
    }
  }
  return out;
}

async function _readHttpError(res) {
  const ct = res.headers.get('content-type') || '';
  if (ct.includes('application/json')) {
    const data = await res.json().catch(() => null);
    if (!data) return '';
    if (typeof data.detail === 'string') return data.detail;
    if (typeof data.error === 'string') return data.error;
    if (data.detail && Array.isArray(data.detail) && data.detail.length) return String(data.detail[0]);
    if (typeof data === 'object') {
      const entries = Object.entries(data);
      if (entries.length) {
        const [k, v] = entries[0];
        if (Array.isArray(v) && v.length) return `${k}: ${String(v[0])}`;
        return `${k}: ${String(v)}`;
      }
    }
    return '';
  }
  return await res.text().catch(() => '');
}

async function downloadFile(urlOrUrls, fallbackName) {
  const candidates = _downloadCandidates(urlOrUrls);
  let lastError = null;
  let res = null;

  for (const url of candidates) {
    try {
      const cur = await fetch(url, { credentials: 'same-origin' });
      if (cur.ok) {
        res = cur;
        break;
      }
      const txt = await _readHttpError(cur);
      if (cur.status !== 404) {
        lastError = new Error((txt || '').trim() || `HTTP ${cur.status}`);
      }
    } catch (err) {
      lastError = err instanceof Error ? err : new Error(String(err || 'download failed'));
    }
  }

  if (!res) {
    if (lastError) throw lastError;
    throw new Error('HTTP 404');
  }

  const blob = await res.blob();
  let filename = fallbackName || 'download';
  const cd = res.headers.get('content-disposition') || '';
  const m = cd.match(/filename\*=UTF-8''([^;]+)|filename="?([^";]+)"?/i);
  if (m) {
    try { filename = decodeURIComponent(m[1] || m[2] || filename); } catch { filename = (m[1] || m[2] || filename); }
  }
  const a = document.createElement('a');
  const objUrl = URL.createObjectURL(blob);
  a.href = objUrl;
  a.download = filename;
  a.style.display = 'none';
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(objUrl), 1500);
}

  function el(tag, attrs = {}, children = []) {
    const e = document.createElement(tag);
    Object.entries(attrs).forEach(([k, v]) => {
      if (v === undefined || v === null) return;
      if (k === 'class') e.className = v;
      else if (k === 'html') e.innerHTML = v;
      else if (k.startsWith('data-')) e.setAttribute(k, v);
      else if (k in e) e[k] = v;
      else e.setAttribute(k, v);
    });
    (Array.isArray(children) ? children : [children]).forEach(c => {
      if (c == null) return;
      if (typeof c === 'string') e.appendChild(document.createTextNode(c));
      else e.appendChild(c);
    });
    return e;
  }

  function fmtDate(iso) {
    if (!iso) return '';
    try { return new Date(iso).toLocaleDateString(); } catch { return ''; }
  }
  function fmtTime(iso) {
    if (!iso) return '';
    try { return new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }); } catch { return ''; }
  }

  function qs(sel, root = document) { return root.querySelector(sel); }

  // -----------------------------
  // Universal modal (lazy lookup: modal markup can be after scripts)
  // -----------------------------
  let __modal = null;

  function ensureModal() {
    if (__modal && __modal.overlay) return __modal;
    __modal = {
      overlay: document.getElementById('uiModal'),
      title: document.getElementById('uiModalTitle'),
      body: document.getElementById('uiModalBody'),
      actions: document.getElementById('uiModalActions'),
      closeBtn: document.getElementById('uiModalClose'),
    };
    return __modal;
  }

  function modalClose() {
    const m = ensureModal();
    if (!m.overlay) return;
    m.overlay.classList.remove('open');
    m.overlay.hidden = true;
    document.body.classList.remove('modal-open');
    if (m.body) m.body.innerHTML = '';
    if (m.actions) m.actions.innerHTML = '';
    try { document.dispatchEvent(new CustomEvent('neo:modal-close')); } catch (_) {}
  }

  function __modalOpen(title, bodyNode, actionNodes = [], _retry = false) {
    const m = ensureModal();
    if (!m.overlay) {
      if (!_retry) setTimeout(() => __modalOpen(title, bodyNode, actionNodes, true), 0);
      return;
    }

    // bind close handlers once
    if (m.closeBtn && !m.closeBtn.__neoBound) {
      m.closeBtn.__neoBound = true;
      m.closeBtn.addEventListener('click', modalClose);
    }
    if (m.overlay && !m.overlay.__neoBound) {
      m.overlay.__neoBound = true;
      m.overlay.addEventListener('click', (e) => {
        if (e.target === m.overlay) modalClose();
      });
    }

    if (m.title) m.title.textContent = title || '—';
    if (m.body) {
      m.body.innerHTML = '';
      if (typeof bodyNode === 'string') m.body.innerHTML = bodyNode;
      else if (bodyNode) m.body.appendChild(bodyNode);
    }
    if (m.actions) {
      m.actions.innerHTML = '';
      (Array.isArray(actionNodes) ? actionNodes : [actionNodes]).forEach(n => {
        if (n) m.actions.appendChild(n);
      });
    }

    m.overlay.hidden = false;
    m.overlay.classList.add('open');
    document.body.classList.add('modal-open');
  }

  function modalOpen(title, bodyNode, actionNodes = []) {
    __modalOpen(title, bodyNode, actionNodes, false);
  }


  // -----------------------------
  // Minimal canvas charts (no external libs) (no external libs)
  // -----------------------------
  function _clearCanvas(cv) {
    const ctx = cv.getContext('2d');
    ctx.clearRect(0, 0, cv.width, cv.height);
    return ctx;
  }

  function drawBarChart(cv, labels, values) {
    if (!cv) return;
    const ctx = _clearCanvas(cv);
    const w = cv.width, h = cv.height;
    const pad = 34;
    const max = Math.max(1, ...values);

    ctx.globalAlpha = 1;
    ctx.strokeStyle = 'rgba(255,255,255,0.10)';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(pad, 10);
    ctx.lineTo(pad, h - pad);
    ctx.lineTo(w - 10, h - pad);
    ctx.stroke();

    const n = Math.max(1, values.length);
    const gap = 10;
    const barW = Math.max(10, ((w - pad - 20) - gap * (n - 1)) / n);
    const baseY = h - pad;

    ctx.font = '11px ui-sans-serif, -apple-system, Segoe UI, Arial';
    ctx.fillStyle = 'rgba(230,232,235,0.78)';

    values.forEach((v, i) => {
      const x = pad + i * (barW + gap);
      const bh = Math.round(((h - pad - 24) * v) / max);
      const y = baseY - bh;

      // bar
      ctx.fillStyle = 'rgba(124,140,255,0.70)';
      ctx.fillRect(x, y, barW, bh);

      // value
      ctx.fillStyle = 'rgba(230,232,235,0.85)';
      ctx.fillText(String(v), x + 2, y - 6);

      // label (truncate)
      ctx.fillStyle = 'rgba(154,160,166,0.95)';
      const lab = String(labels[i] ?? '').slice(0, 10);
      ctx.fillText(lab, x + 2, h - 14);
    });
  }

  function drawLineChart(cv, series) {
    if (!cv) return;
    const ctx = _clearCanvas(cv);
    const w = cv.width, h = cv.height;
    const pad = 34;

    // build unified X axis (days)
    const days = Array.from(new Set(series.flatMap(s => s.points.map(p => p.day)))).sort();
    const max = Math.max(1, ...series.flatMap(s => s.points.map(p => p.count)));

    // axes
    ctx.strokeStyle = 'rgba(255,255,255,0.10)';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(pad, 10);
    ctx.lineTo(pad, h - pad);
    ctx.lineTo(w - 10, h - pad);
    ctx.stroke();

    const plotW = (w - pad - 20);
    const plotH = (h - pad - 24);
    const xStep = days.length > 1 ? plotW / (days.length - 1) : plotW;

    function xy(day, count, idx) {
      const x = pad + (idx * xStep);
      const y = (h - pad) - (plotH * (count / max));
      return [x, y];
    }

    // draw grid (few lines)
    ctx.strokeStyle = 'rgba(255,255,255,0.06)';
    for (let i = 1; i <= 3; i++) {
      const y = 10 + (plotH * i / 4);
      ctx.beginPath();
      ctx.moveTo(pad, y);
      ctx.lineTo(w - 10, y);
      ctx.stroke();
    }

    // colors (fixed palette)
    const palette = ['rgba(0,229,255,0.85)', 'rgba(124,140,255,0.85)', 'rgba(61,255,176,0.85)', 'rgba(255,176,32,0.85)'];

    series.forEach((s, si) => {
      const color = palette[si % palette.length];
      ctx.strokeStyle = color;
      ctx.lineWidth = 2;
      ctx.beginPath();
      days.forEach((d, idx) => {
        const p = s.points.find(pp => pp.day === d);
        const c = p ? p.count : 0;
        const [x, y] = xy(d, c, idx);
        if (idx === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      });
      ctx.stroke();

      // dots
      ctx.fillStyle = color;
      days.forEach((d, idx) => {
        const p = s.points.find(pp => pp.day === d);
        const c = p ? p.count : 0;
        const [x, y] = xy(d, c, idx);
        ctx.beginPath();
        ctx.arc(x, y, 2.5, 0, Math.PI * 2);
        ctx.fill();
      });
    });

    // x labels (sparse)
    ctx.font = '10px ui-monospace, Menlo, Consolas';
    ctx.fillStyle = 'rgba(154,160,166,0.95)';
    const step = Math.max(1, Math.round(days.length / 6));
    days.forEach((d, idx) => {
      if (idx % step !== 0 && idx !== days.length - 1) return;
      const label = d.slice(5); // MM-DD
      const x = pad + idx * xStep;
      ctx.fillText(label, x - 10, h - 14);
    });
  }

  function drawDonutChart(cv, value, total, centerTop, centerBottom) {
    if (!cv) return;
    const ctx = _clearCanvas(cv);
    const w = cv.width, h = cv.height;
    const cx = Math.floor(w / 2), cy = Math.floor(h / 2);
    const r = Math.floor(Math.min(w, h) * 0.30);
    const thickness = Math.max(10, Math.floor(r * 0.35));

    const v = Math.max(0, Number(value || 0));
    const t = Math.max(1, Number(total || 1));
    const pct = Math.max(0, Math.min(1, v / t));

    // background ring
    ctx.lineWidth = thickness;
    ctx.lineCap = 'round';
    ctx.strokeStyle = 'rgba(255,255,255,0.10)';
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.stroke();

    // progress arc (starts at top)
    ctx.strokeStyle = 'rgba(0,229,255,0.88)';
    ctx.beginPath();
    ctx.arc(cx, cy, r, -Math.PI / 2, (-Math.PI / 2) + (Math.PI * 2 * pct));
    ctx.stroke();

    // center text
    ctx.fillStyle = 'rgba(230,232,235,0.92)';
    ctx.font = '600 26px ui-sans-serif, -apple-system, Segoe UI, Arial';
    const big = `${Math.round(pct * 100)}%`;
    const bigW = ctx.measureText(big).width;
    ctx.fillText(big, cx - bigW / 2, cy + 6);

    ctx.fillStyle = 'rgba(154,160,166,0.95)';
    ctx.font = '11px ui-sans-serif, -apple-system, Segoe UI, Arial';
    const t1 = String(centerTop || '');
    const t2 = String(centerBottom || '');
    if (t1) {
      const w1 = ctx.measureText(t1).width;
      ctx.fillText(t1, cx - w1 / 2, cy - 20);
    }
    if (t2) {
      const w2 = ctx.measureText(t2).width;
      ctx.fillText(t2, cx - w2 / 2, cy + 28);
    }
  }

  function drawHeatmapChart(cv, matrix, opts = {}) {
    if (!cv) return;
    const ctx = _clearCanvas(cv);
    const w = cv.width, h = cv.height;
    const rows = matrix?.length || 0;
    const cols = (rows ? (matrix[0]?.length || 0) : 0);
    if (!rows || !cols) {
      ctx.fillStyle = 'rgba(154,160,166,0.85)';
      ctx.font = '12px ui-sans-serif, -apple-system, Segoe UI, Arial';
      ctx.fillText('нет данных', 20, 30);
      return;
    }

    const pad = 36;
    const cw = (w - pad - 10) / cols;
    const ch = (h - pad - 10) / rows;
    let max = 1;
    for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) max = Math.max(max, Number(matrix[r][c] || 0));

    // axes labels
    const wd = opts.weekdayLabels || ['sun','mon','tue','wed','thu','fri','sat'];
    ctx.font = '10px ui-monospace, Menlo, Consolas';
    ctx.fillStyle = 'rgba(154,160,166,0.95)';
    for (let r = 0; r < rows; r++) {
      const y = 10 + r * ch + ch * 0.65;
      ctx.fillText(String(wd[r] || r), 8, y);
    }
    const step = Math.max(1, Math.round(cols / 6));
    for (let c = 0; c < cols; c++) {
      if (c % step !== 0 && c !== cols - 1) continue;
      const x = pad + c * cw;
      ctx.fillText(String(c).padStart(2,'0'), x, h - 12);
    }

    // cells
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const v = Number(matrix[r][c] || 0);
        const a = 0.06 + 0.84 * (v / max);
        ctx.fillStyle = `rgba(0,229,255,${a.toFixed(3)})`;
        const x = pad + c * cw;
        const y = 10 + r * ch;
        ctx.fillRect(x, y, cw - 2, ch - 2);
      }
    }

    // border
    ctx.strokeStyle = 'rgba(255,255,255,0.10)';
    ctx.lineWidth = 1;
    ctx.strokeRect(pad, 10, (w - pad - 10), (h - pad - 10));
  }

  // -----------------------------

  // Export core helpers
  Object.assign(NEO, {
    t,
    getCookie,
    apiFetch,
    apiFetchList,
    apiFetchPaged,
    unwrapPaged,
    normalizeExportFormat,
    buildReportExportUrls,
    downloadFile,
    el,
    fmtDate,
    fmtTime,
    qs,
    modalOpen,
    modalClose,
    drawBarChart,
    drawLineChart,
    drawDonutChart,
    drawHeatmapChart,
  });
})();
