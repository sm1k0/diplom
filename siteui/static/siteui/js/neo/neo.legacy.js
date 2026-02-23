(function () {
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

  async function apiFetch(url, options = {}) {
    const opts = { ...options };
    opts.credentials = 'same-origin';
    opts.headers = {
      'Accept': 'application/json',
      ...(opts.headers || {}),
    };
    if (!opts.method) opts.method = 'GET';

    const method = String(opts.method).toUpperCase();
    if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
      const csrf = getCookie('csrftoken');
      if (csrf) opts.headers['X-CSRFToken'] = csrf;
      if (opts.body && !(opts.body instanceof FormData) && !opts.headers['Content-Type']) {
        opts.headers['Content-Type'] = 'application/json';
      }
    }

    const res = await fetch(url, opts);
    const ct = res.headers.get('content-type') || '';
    const data = ct.includes('application/json')
      ? await res.json().catch(() => null)
      : await res.text().catch(() => null);

    if (!res.ok) {
      const msg = (data && (data.detail || data.error)) ? (data.detail || data.error) : `HTTP ${res.status}`;
      const err = new Error(msg);
      err.status = res.status;
      err.data = data;
      throw err;
    }
    return data;
  }


// -----------------------------
// File download helpers (blob)
// -----------------------------
function normalizeExportFormat(fmt) {
  const x = String(fmt || 'docx').toLowerCase().trim().replace(/^\./, '');
  const map = { dock: 'docx', doc: 'docx', word: 'docx', msword: 'docx', excel: 'xlsx', xls: 'xlsx' };
  return map[x] || x;
}

async function downloadFile(url, fallbackName) {
  const res = await fetch(url, { credentials: 'same-origin' });
  if (!res.ok) {
    const txt = await res.text().catch(() => '');
    throw new Error(txt || `HTTP ${res.status}`);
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
  // Universal modal
  // -----------------------------
  const __modal = {
    overlay: document.getElementById('uiModal'),
    title: document.getElementById('uiModalTitle'),
    body: document.getElementById('uiModalBody'),
    actions: document.getElementById('uiModalActions'),
    closeBtn: document.getElementById('uiModalClose'),
  };

  function modalClose() {
    if (!__modal.overlay) return;
    __modal.overlay.hidden = true;
    if (__modal.body) __modal.body.innerHTML = '';
    if (__modal.actions) __modal.actions.innerHTML = '';
  }

  function modalOpen(title, bodyNode, actionNodes = []) {
    if (!__modal.overlay) return;
    if (__modal.title) __modal.title.textContent = title || '—';
    if (__modal.body) {
      __modal.body.innerHTML = '';
      if (typeof bodyNode === 'string') __modal.body.innerHTML = bodyNode;
      else if (bodyNode) __modal.body.appendChild(bodyNode);
    }
    if (__modal.actions) {
      __modal.actions.innerHTML = '';
      (Array.isArray(actionNodes) ? actionNodes : [actionNodes]).forEach(n => { if (n) __modal.actions.appendChild(n); });
    }
    __modal.overlay.hidden = false;
  }

  if (__modal.closeBtn) __modal.closeBtn.addEventListener('click', modalClose);
  if (__modal.overlay) {
    __modal.overlay.addEventListener('click', (e) => {
      if (e.target === __modal.overlay) modalClose();
    });
  }


  // -----------------------------
  // Minimal canvas charts (no external libs)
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
  // UI: sidebar toggle
  // -----------------------------
  const btn = document.getElementById('toggleSidebar');
  const sidebar = document.getElementById('sidebar');
  if (btn && sidebar) btn.addEventListener('click', () => sidebar.classList.toggle('collapsed'));

  // -----------------------------
  // Toasts
  // -----------------------------
  const toastStack = document.getElementById('toastStack');
  function showToast(text, kind = 'info') {
    if (!toastStack) return;
    const item = el('div', { class: `toast-item ${kind}` }, [
      el('div', { class: 'toast-text' }, String(text ?? '')),
      el('button', { class: 'toast-x', type: 'button' }, '×'),
    ]);
    qs('.toast-x', item).addEventListener('click', () => item.remove());
    toastStack.appendChild(item);
    setTimeout(() => item.remove(), 5000);
  }

  // -----------------------------
  // Notifications badge + WS
  // -----------------------------
  const notifBadge = document.getElementById('notifBadge');

  async function refreshNotifBadge() {
    if (!notifBadge) return;
    try {
      const d = await apiFetch('/api/notifications/unread-count/');
      const cnt = (d && typeof d.unread === 'number') ? d.unread : 0;
      notifBadge.hidden = cnt <= 0;
      if (cnt > 0) notifBadge.textContent = String(cnt > 99 ? '99+' : cnt);
    } catch { /* ignore */ }
  }

  function connectNotifWS() {
    const proto = window.location.protocol === 'https:' ? 'wss' : 'ws';
    const wsUrl = `${proto}://${window.location.host}/ws/notifications/`;
    let ws;
    try { ws = new WebSocket(wsUrl); } catch { return; }
    ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data);
        if (msg && (msg.title || msg.text)) showToast(msg.title || msg.text, 'info');
        refreshNotifBadge();
      } catch { /* ignore */ }
    };
    ws.onclose = () => setTimeout(connectNotifWS, 1500);
  }

  refreshNotifBadge();
  connectNotifWS();

  // -----------------------------
  // Hotkeys
  // -----------------------------
  const searchInput = document.querySelector('.search-form input[name="q"]');
  document.addEventListener('keydown', (e) => {
    const isMac = navigator.platform.toLowerCase().includes('mac');
    const mod = isMac ? e.metaKey : e.ctrlKey;
    const key = e.key.toLowerCase();

    if (mod && key === 'k') {
      if (searchInput) { e.preventDefault(); searchInput.focus(); }
    }
    if (key === 'n' && !(mod || e.altKey) && document.activeElement !== searchInput) {
      const tag = (document.activeElement && document.activeElement.tagName || '').toLowerCase();
      if (tag === 'input' || tag === 'textarea' || tag === 'select') return;
      window.location.href = '/tasks/create/';
    }
  });

  // -----------------------------
// Chat WS (messages page)
// -----------------------------
(function initChatWS() {
  const chatRoot = document.getElementById('chatRoot');
  if (!chatRoot) return;

  const chatId = chatRoot.getAttribute('data-chat-id');
  const chatMessages = document.getElementById('chatMessages');
  const chatInput = document.getElementById('chatInput');
  const chatSend = document.getElementById('chatSend');

  if (!chatId || !chatMessages || !chatInput || !chatSend) return;

  const proto = window.location.protocol === 'https:' ? 'wss' : 'ws';
  const wsUrl = `${proto}://${window.location.host}/ws/chats/${chatId}/`;
  let ws = null;

  function appendBubble(msg) {
    const me = window.__USER_ID && msg.sender_id === window.__USER_ID;
    const bubble = el('div', { class: 'bubble' + (me ? ' me' : '') }, [
      el('div', { class: 'bubble-head' }, [
        el('div', { class: 'badge badge-dim' }, msg.sender_username || 'system'),
        el('div', { class: 'muted mono' }, msg.created_at ? fmtTime(msg.created_at) : ''),
      ]),
      el('div', { class: 'bubble-body' }, msg.body || ''),
    ]);
    chatMessages.appendChild(bubble);
    chatMessages.scrollTop = chatMessages.scrollHeight;
  }

  function connect() {
    ws = new WebSocket(wsUrl);
    ws.onmessage = (event) => {
      try { appendBubble(JSON.parse(event.data)); } catch { /* ignore */ }
    };
    ws.onclose = () => setTimeout(connect, 1200);
  }
  connect();

  function send() {
    const text = (chatInput.value || '').trim();
    if (!text) return;
    if (!ws || ws.readyState !== WebSocket.OPEN) return showToast('чат: соединение не готово', 'error');
    ws.send(JSON.stringify({ body: text }));
    chatInput.value = '';
  }

  chatSend.addEventListener('click', (e) => { e.preventDefault(); send(); });
  chatInput.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); } });
})();

// -----------------------------
// Direct dialogs (messages page)
// -----------------------------
(function initDirectDialogsUI() {
  const btn = document.getElementById('newDirectBtn');
  if (!btn) return;

  btn.onclick = async () => {
    try {
      const workspaces = await apiFetch('/api/workspaces/');
      const errBox = el('div', { class: 'alert alert-danger', hidden: true });

      const wsSel = el('select', { class: 'select' });
      wsSel.appendChild(el('option', { value: '' }, 'выберите воркспейс'));
      (workspaces || []).forEach(ws => wsSel.appendChild(el('option', { value: String(ws.id) }, ws.name)));

      const userSearch = el('input', { class: 'input', placeholder: 'поиск пользователя…' });
      const userSel = el('select', { class: 'select' });
      userSel.appendChild(el('option', { value: '' }, 'выберите пользователя'));

      let allMembers = [];
      async function loadMembers() {
        const wid = wsSel.value;
        allMembers = [];
        userSel.innerHTML = '';
        userSel.appendChild(el('option', { value: '' }, 'выберите пользователя'));
        if (!wid) return;
        const ms = await apiFetch(`/api/workspaces/${wid}/members/`);
        allMembers = (ms || []).filter(m => m.is_active).filter(m => !(window.__USER_ID && Number(m.user_id) === Number(window.__USER_ID)));
        renderUsers();
      }

      function renderUsers() {
        const q = (userSearch.value || '').toLowerCase().trim();
        userSel.innerHTML = '';
        userSel.appendChild(el('option', { value: '' }, 'выберите пользователя'));
        const list = allMembers
          .filter(m => !q || String(m.user_username || '').toLowerCase().includes(q) || String(m.user_email || '').toLowerCase().includes(q))
          .slice(0, 200);
        list.forEach(m => {
          const label = `${m.user_username || ('user #' + m.user_id)}${m.user_email ? ' · ' + m.user_email : ''}`;
          userSel.appendChild(el('option', { value: String(m.user_id) }, label));
        });
        if (!list.length) {
          userSel.appendChild(el('option', { value: '' }, 'нет подходящих пользователей'));
        }
      }

      wsSel.addEventListener('change', () => loadMembers().catch(e => showToast(e.message || 'не удалось загрузить участников', 'error')));
      userSearch.addEventListener('input', () => renderUsers());

      const body = el('div', {}, [
        errBox,
        el('div', { class: 'field' }, [el('label', { class: 'label' }, 'воркспейс'), wsSel]),
        el('div', { class: 'field' }, [el('label', { class: 'label' }, 'пользователь'), userSearch, userSel]),
        el('div', { class: 'muted', style: 'margin-top:8px' }, 'диалог создаётся только с участником выбранного воркспейса'),
      ]);

      const btnCancel = el('button', { class: 'btn btn-ghost', type: 'button' }, 'отмена');
      btnCancel.onclick = () => modalClose();

      const btnCreate = el('button', { class: 'btn btn-primary', type: 'button' }, 'создать');
      btnCreate.onclick = async () => {
        errBox.hidden = true;
        errBox.textContent = '';
        try {
          const wid = wsSel.value;
          const uid = userSel.value;
          if (!wid) throw new Error('выберите воркспейс');
          if (!uid) throw new Error('выберите пользователя');
          const chat = await apiFetch('/api/chat/chats/', {
            method: 'POST',
            body: JSON.stringify({ workspace_id: Number(wid), type_id: 1, target_user_id: Number(uid) }),
          });
          modalClose();
          window.location.href = `/messages/?chat=${chat.id}`;
        } catch (e) {
          errBox.hidden = false;
          errBox.textContent = e.message || 'не удалось создать диалог';
        }
      };

      modalOpen('новый диалог', body, [btnCancel, btnCreate]);
    } catch (e) {
      showToast(e.message || 'не удалось открыть форму', 'error');
    }
  };
})();

// -----------------------------
  // SPA-ish page loaders
  // -----------------------------
  const pageRoot = document.getElementById('pageRoot');
  const page = pageRoot ? pageRoot.dataset.page : null;


  // -----------------------------
  // Focus mode (hide sidebar)
  // -----------------------------
  function initFocusMode() {
    const btn = document.getElementById('toggleFocus');
    const body = document.body;
    const KEY = 'tusk_focus_mode';
    function set(v) {
      if (v) body.classList.add('focus');
      else body.classList.remove('focus');
      try { localStorage.setItem(KEY, v ? '1' : '0'); } catch {}
    }
    // restore
    try { if (localStorage.getItem(KEY) === '1') body.classList.add('focus'); } catch {}
    if (btn) btn.addEventListener('click', () => set(!body.classList.contains('focus')));
    document.addEventListener('keydown', (e) => {
      if (e.altKey && (e.key || '').toLowerCase() === 'f') {
        e.preventDefault();
        set(!body.classList.contains('focus'));
      }
    }, true);
  }

  // -----------------------------
  // Command palette (Ctrl+K / ⌘K)
  // -----------------------------
  function initCmdk() {
    const overlay = document.getElementById('cmdkOverlay');
    const input = document.getElementById('cmdkInput');
    const list = document.getElementById('cmdkList');
    const closeBtn = document.getElementById('cmdkCloseBtn');
    if (!overlay || !input || !list) return;

    let isOpen = false;
    let activeIndex = -1;
    let flatItems = [];
    let lastFocus = null;
    let abortCtl = null;

    function render(itemsBySection) {
      list.innerHTML = '';
      flatItems = [];
      activeIndex = -1;

      const sections = Object.entries(itemsBySection).filter(([, arr]) => (arr || []).length);
      if (!sections.length) {
        list.appendChild(el('div', { class: 'cmdk-empty muted' }, 'ничего не найдено'));
        return;
      }

      sections.forEach(([title, arr]) => {
        list.appendChild(el('div', { class: 'cmdk-section' }, title));
        arr.forEach((it) => {
          const node = el('div', { class: 'cmdk-item', role: 'option', tabIndex: -1, 'data-href': it.href }, [
            el('div', { class: 'cmdk-item-title' }, it.title),
            it.meta ? el('div', { class: 'cmdk-item-meta muted' }, it.meta) : null,
          ]);
          node.addEventListener('click', () => {
            window.location.href = it.href;
          });
          list.appendChild(node);
          flatItems.push(node);
        });
      });

      // preselect first item
      if (flatItems.length) setActive(0);
    }

    function setActive(idx) {
      flatItems.forEach(n => n.classList.remove('active'));
      activeIndex = Math.max(0, Math.min(idx, flatItems.length - 1));
      const node = flatItems[activeIndex];
      if (node) {
        node.classList.add('active');
        node.scrollIntoView({ block: 'nearest' });
      }
    }

    function open() {
      if (isOpen) return;
      isOpen = true;
      lastFocus = document.activeElement;
      overlay.hidden = false;
      overlay.classList.add('open');
      document.body.classList.add('modal-open');
      input.value = '';
      list.innerHTML = '';
      flatItems = [];
      activeIndex = -1;
      window.setTimeout(() => input.focus(), 0);
    }

    function close() {
      if (!isOpen) return;
      isOpen = false;
      overlay.classList.remove('open');
      overlay.hidden = true;
      document.body.classList.remove('modal-open');
      if (abortCtl) { try { abortCtl.abort(); } catch {} abortCtl = null; }
      if (lastFocus && lastFocus.focus) {
        try { lastFocus.focus(); } catch {}
      }
    }

    function toggle() {
      if (isOpen) close(); else open();
    }

    // close on backdrop click
    overlay.addEventListener('mousedown', (e) => {
      if (e.target === overlay) close();
    });

    if (closeBtn) closeBtn.addEventListener('click', close);

    // global hotkeys (capture to always work even when input focused)
    document.addEventListener('keydown', (e) => {
      const key = (e.key || '').toLowerCase();
      const isK = key === 'k';
      const isCmdK = (isK && (e.ctrlKey || e.metaKey));
      if (isCmdK) {
        e.preventDefault();
        toggle();
        return;
      }
      if (isOpen && key === 'escape') {
        e.preventDefault();
        close();
        return;
      }
      if (!isOpen) return;

      if (key === 'arrowdown') { e.preventDefault(); if (flatItems.length) setActive(activeIndex + 1); }
      if (key === 'arrowup') { e.preventDefault(); if (flatItems.length) setActive(activeIndex - 1); }
      if (key === 'enter') {
        const node = flatItems[activeIndex];
        if (node) {
          const href = node.getAttribute('data-href');
          if (href) { e.preventDefault(); window.location.href = href; }
        }
      }
    }, true);

    // fetch search results
    let timer = null;
    input.addEventListener('input', () => {
      const q = (input.value || '').trim();
      if (timer) window.clearTimeout(timer);
      timer = window.setTimeout(async () => {
        if (!isOpen) return;
        if (!q) { list.innerHTML = ''; flatItems = []; activeIndex = -1; return; }

        if (abortCtl) { try { abortCtl.abort(); } catch {} }
        abortCtl = new AbortController();

        try {
          const data = await apiFetch(`/api/reports/search/?q=${encodeURIComponent(q)}`, { signal: abortCtl.signal });
          const projects = (data.projects || []).map(p => ({
            title: `${p.key} · ${p.name}`,
            meta: 'проект',
            href: `/projects/${p.id}/`,
          }));
          const tasks = (data.tasks || []).map(tk => ({
            title: tk.title,
            meta: `${tk.project_key || ''} · ${tk.status_name || ''}`.trim(),
            href: `/tasks/${tk.id}/`,
          }));
          const messages = (data.messages || []).slice(0, 15).map(m => ({
            title: m.body,
            meta: `${m.sender} · ${fmtDate(m.created_at)} ${fmtTime(m.created_at)}`.trim(),
            href: `/messages/?chat=${m.chat_id}`,
          }));

          render({
            'проекты': projects,
            'задачи': tasks,
            'сообщения': messages,
          });
        } catch (err) {
          if (String(err.message || '').includes('aborted')) return;
          list.innerHTML = '';
          list.appendChild(el('div', { class: 'cmdk-empty muted' }, `ошибка: ${err.message}`));
        }
      }, 180);
    });

    // expose for debugging if needed
    window.__CMDK = { open, close, toggle };
  }


  initFocusMode();
  initCmdk();

  // -----------------------------
  // Motion: ripple + stagger reveal
  // -----------------------------
  const reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  (function initRipples() {
    if (reduceMotion) return;
    document.addEventListener('click', (e) => {
      const target = e.target && e.target.closest && e.target.closest('.btn, .icon-btn, .nav-item');
      if (!target) return;
      const rect = target.getBoundingClientRect();
      const r = document.createElement('span');
      r.className = 'ripple';
      // center the 140px ripple under cursor
      r.style.left = `${(e.clientX - rect.left) - 70}px`;
      r.style.top = `${(e.clientY - rect.top) - 70}px`;
      const prevPos = target.style.position;
      if (!prevPos || prevPos === 'static') target.style.position = 'relative';
      target.style.overflow = 'hidden';
      target.appendChild(r);
      window.setTimeout(() => r.remove(), 650);
    }, { passive: true });
  })();

  // Subtle 3D tilt for glass cards (neo-tech feel)
  (function initTilt() {
    // tilt disabled: раздражает и ломает UX
    return;
    if (reduceMotion) return; /* tilt disabled */
    const max = 6; // degrees
    function onMove(e) {
      const el = e.currentTarget;
      const r = el.getBoundingClientRect();
      const cx = (e.clientX - r.left) / r.width;
      const cy = (e.clientY - r.top) / r.height;
      const rx = (0.5 - cy) * max;
      const ry = (cx - 0.5) * max;
      el.style.transform = `perspective(700px) rotateX(${rx}deg) rotateY(${ry}deg) translateZ(0)`;
    }
    function onLeave(e) {
      const el = e.currentTarget;
      el.style.transform = '';
    }
    document.addEventListener('mouseover', (e) => {
      const card = e.target && e.target.closest && e.target.closest('.card.glass');
      if (!card || card.__tiltBound) return;
      card.__tiltBound = true;
      card.addEventListener('mousemove', onMove);
      card.addEventListener('mouseleave', onLeave);
    });
  })();

  function revealNow(selector) {
    if (reduceMotion) return;
    const items = document.querySelectorAll(selector);
    items.forEach((node, i) => {
      node.classList.add('reveal');
      node.style.animationDelay = `${Math.min(14, i) * 40}ms`;
    });
  }

  async function loadDashboard() {
    try {
      const s = await apiFetch('/api/reports/summary/');
      const cards = document.getElementById('dashCards');
      if (cards) {
        cards.innerHTML = '';
        [[t('dash_tasks'), s.total_tasks], [t('dash_done'), s.done_tasks], [t('dash_overdue'), s.overdue_tasks], [t('dash_assigned'), s.assigned_to_me]]
          .forEach(([label, value]) => cards.appendChild(el('div', { class: 'card glass' }, [
            el('div', { class: 'card-label muted' }, label),
            el('div', { class: 'card-value' }, String(value ?? 0)),
            el('div', { class: 'card-line' }),
          ])));
      }
      const activity = await apiFetch('/api/audit/');
      const list = document.getElementById('dashActivity');
      if (list) {
        list.innerHTML = '';
        (activity || []).slice(0, 10).forEach(a => list.appendChild(el('div', { class: 'list-item' }, [
          el('div', { class: 'pill' }, fmtTime(a.created_at)),
          el('div', { class: 'list-text' }, `${a.entity_type}:${a.action}`),
        ])));
        if (!list.children.length) list.appendChild(el('div', { class: 'muted' }, 'нет событий'));
      }
    } catch (e) { showToast(`dashboard: ${e.message}`, 'error'); }
  }

  async function loadProjectsList() {
    const grid = document.getElementById('projectsGrid');
    if (!grid) return;

    
const newBtn = document.getElementById('newProjectBtn');
if (newBtn) {
  newBtn.onclick = async () => {
    try {
      const workspaces = await apiFetch('/api/workspaces/');

      const errBox = el('div', { class: 'alert alert-danger', hidden: true });
      const wsSel = el('select', { class: 'select', id: 'npWsSel' });
      wsSel.appendChild(el('option', { value: '' }, 'выберите воркспейс'));
      (workspaces || []).forEach(ws => wsSel.appendChild(el('option', { value: String(ws.id) }, ws.name)));
      wsSel.appendChild(el('option', { value: '__new__' }, 'создать новый воркспейс…'));

      const wsName = el('input', { class: 'input', id: 'npWsName', placeholder: 'название воркспейса', hidden: (workspaces && workspaces.length) ? true : false });
      const wsSlug = el('input', { class: 'input', id: 'npWsSlug', placeholder: 'slug (например mpt-1)', hidden: (workspaces && workspaces.length) ? true : false });

      const keyInput = el('input', { class: 'input', id: 'npKey', placeholder: 'ключ проекта (например DIP)' });
      const nameInput = el('input', { class: 'input', id: 'npName', placeholder: 'название проекта' });
      const descInput = el('textarea', { class: 'textarea', id: 'npDesc', rows: 4, placeholder: 'описание (необязательно)' });

      function slugify(x) {
        return String(x || '').toLowerCase().trim()
          .replace(/[^a-z0-9а-яё\s-]/gi, '')
          .replace(/\s+/g, '-')
          .replace(/-+/g, '-')
          .replace(/^-|-$/g, '')
          || ('ws-' + Math.random().toString(36).slice(2, 8));
      }

      if (!workspaces || !workspaces.length) {
        wsSel.value = '__new__';
        wsName.hidden = false;
        wsSlug.hidden = false;
      }

      wsSel.addEventListener('change', () => {
        const isNew = wsSel.value === '__new__';
        wsName.hidden = !isNew;
        wsSlug.hidden = !isNew;
        if (isNew && wsName.value && !wsSlug.value) wsSlug.value = slugify(wsName.value);
      });
      wsName.addEventListener('input', () => {
        if (wsSel.value === '__new__') wsSlug.value = slugify(wsName.value);
      });

      const form = el('div', {}, [
        errBox,
        el('div', { class: 'field' }, [el('label', { class: 'label' }, 'воркспейс'), wsSel]),
        el('div', { class: 'field', id: 'npWsFields' }, [wsName, wsSlug]),
        el('div', { class: 'divider' }),
        el('div', { class: 'field' }, [el('label', { class: 'label' }, 'ключ'), keyInput]),
        el('div', { class: 'field' }, [el('label', { class: 'label' }, 'название'), nameInput]),
        el('div', { class: 'field' }, [el('label', { class: 'label' }, 'описание'), descInput]),
      ]);

      const btnCancel = el('button', { class: 'btn btn-ghost', type: 'button' }, 'отмена');
      btnCancel.onclick = () => modalClose();

      const btnCreate = el('button', { class: 'btn btn-primary', type: 'button' }, 'создать');
      btnCreate.onclick = async () => {
        errBox.hidden = true;
        errBox.textContent = '';

        try {
          let workspace_id = wsSel.value;
          if (!workspace_id) {
            throw new Error('выберите воркспейс');
          }
          if (workspace_id === '__new__') {
            const name = (wsName.value || '').trim();
            if (!name) throw new Error('введите название воркспейса');
            const slug = (wsSlug.value || '').trim() || slugify(name);
            const ws = await apiFetch('/api/workspaces/', { method: 'POST', body: JSON.stringify({ name, slug }) });
            workspace_id = String(ws.id);
          }

          const key = (keyInput.value || '').trim().toUpperCase();
          const name = (nameInput.value || '').trim();
          const description = (descInput.value || '').trim();
          if (!key || !name) throw new Error('ключ и название обязательны');

          await apiFetch('/api/projects/', {
            method: 'POST',
            body: JSON.stringify({ workspace_id: Number(workspace_id), key, name, description }),
          });

          modalClose();
          showToast('проект создан');
          await loadProjectsList();
        } catch (e) {
          errBox.hidden = false;
          errBox.textContent = e.message || 'не удалось создать проект';
        }
      };

      modalOpen('создать проект', form, [btnCancel, btnCreate]);
    } catch (e) {
      showToast(e.message || 'не удалось открыть форму', 'error');
    }
  };
}
    try {
      const projects = await apiFetch('/api/projects/');
      grid.innerHTML = '';
      (projects || []).forEach(p => grid.appendChild(el('a', { class: 'card glass project-card', href: `/projects/${p.id}/` }, [
        el('div', { class: 'project-top' }, [el('div', { class: 'badge badge-dim mono' }, p.key), el('div', { class: 'muted mono' }, '')]),
        el('div', { class: 'project-name' }, p.name),
        el('div', { class: 'muted' }, p.description || ''),
      ])));
      if (!projects || !projects.length) grid.appendChild(el('div', { class: 'muted' }, 'проектов нет'));
    } catch (e) {
      grid.innerHTML = '';
      grid.appendChild(el('div', { class: 'muted' }, e.message));
    }
  }

  async function loadCalendar() {
    const grid = document.getElementById('calGrid');
    const projSel = document.getElementById('calProject');
    const rangeEl = document.getElementById('calRange');
    const prevBtn = document.getElementById('calPrev');
    const nextBtn = document.getElementById('calNext');
    const todayBtn = document.getElementById('calToday');
    const reloadBtn = document.getElementById('calReload');
    if (!grid || !projSel) return;

    let weekStart = null; // Date
    const dayNames = ['пн','вт','ср','чт','пт','сб','вс'];

    function startOfWeek(d) {
      const x = new Date(d);
      const day = (x.getDay() + 6) % 7; // Mon=0
      x.setHours(0,0,0,0);
      x.setDate(x.getDate() - day);
      return x;
    }
    function addDays(d, n) {
      const x = new Date(d);
      x.setDate(x.getDate() + n);
      return x;
    }
    function isoDate(d) {
      return new Date(d.getTime() - d.getTimezoneOffset()*60000).toISOString().slice(0,10);
    }

    async function fillProjects() {
      const projs = await apiFetch('/api/projects/');
      projSel.innerHTML = '';
      (projs || []).forEach(p => projSel.appendChild(el('option', { value: p.id }, `${p.key} — ${p.name}`)));
      if (projs && projs.length) projSel.value = String(projs[0].id);
      if (!projs || !projs.length) {
        projSel.innerHTML = '<option value="">нет проектов</option>';
      }
    }

    function renderSkeleton() {
      grid.innerHTML = '';
      for (let i=0;i<7;i++) {
        const d = addDays(weekStart, i);
        grid.appendChild(el('div', { class: 'cal-col' }, [
          el('div', { class: 'cal-head' }, `${dayNames[i]} ${d.getDate()}`),
          el('div', { class: 'cal-body', 'data-day': isoDate(d) }, el('div', { class: 'muted cal-empty' }, 'нет задач')),
        ]));
      }
      const end = addDays(weekStart, 6);
      if (rangeEl) rangeEl.textContent = `${weekStart.toLocaleDateString()} — ${end.toLocaleDateString()}`;
    }

    async function render() {
      if (!projSel.value) {
        grid.innerHTML = '<div class="muted" style="padding:12px">создай проект, чтобы видеть календарь</div>';
        return;
      }
      renderSkeleton();
      const pid = projSel.value;
      const tasks = await apiFetch(`/api/tasks/?project_id=${pid}`);
      const map = new Map();
      for (let i=0;i<7;i++) map.set(isoDate(addDays(weekStart,i)), []);

      (tasks || []).forEach(t => {
        if (!t.due_at) return;
        const d = isoDate(new Date(t.due_at));
        if (!map.has(d)) return;
        map.get(d).push(t);
      });

      map.forEach((items, day) => {
        const body = grid.querySelector(`[data-day="${day}"]`);
        if (!body) return;
        body.innerHTML = '';
        if (!items.length) {
          body.appendChild(el('div', { class: 'muted cal-empty' }, 'нет задач'));
          return;
        }
        items.sort((a,b) => (a.priority||0) - (b.priority||0));
        items.forEach(t => {
          body.appendChild(el('a', { class: 'cal-item', href: `/tasks/${t.id}/` }, [
            el('div', { class: 'mono muted' }, `#${t.id}`),
            el('div', {}, t.title),
          ]));
        });
      });
    }

    await fillProjects();
    weekStart = startOfWeek(new Date());
    await render();

    projSel.onchange = render;
    if (reloadBtn) reloadBtn.onclick = render;
    if (todayBtn) todayBtn.onclick = () => { weekStart = startOfWeek(new Date()); render(); };
    if (prevBtn) prevBtn.onclick = () => { weekStart = addDays(weekStart, -7); render(); };
    if (nextBtn) nextBtn.onclick = () => { weekStart = addDays(weekStart, 7); render(); };
  }

  async function loadProfile() {
    const form = document.getElementById('profileForm');
    if (!form) return;
    try {
      const me = await apiFetch('/api/auth/me/');
      const u = qs('#pfUsername');
      const e = qs('#pfEmail');
      if (u) u.value = me.username || '';
      if (e) e.value = me.email || '';
      const f = qs('#pfFirst');
      const l = qs('#pfLast');
      const a = qs('#pfAvatar');
      if (f) f.value = me.first_name || '';
      if (l) l.value = me.last_name || '';
      if (a) a.value = me.avatar_url || '';
    } catch (err) {
      showToast(err.message, 'error');
    }

    form.onsubmit = async (e) => {
      e.preventDefault();
      const payload = {
        first_name: (qs('#pfFirst')?.value || '').trim(),
        last_name: (qs('#pfLast')?.value || '').trim(),
        avatar_url: (qs('#pfAvatar')?.value || '').trim(),
      };
      try {
        await apiFetch('/api/auth/me/', { method: 'PATCH', body: JSON.stringify(payload) });
        showToast('профиль сохранён');
      } catch (err) {
        showToast(err.message, 'error');
      }
    };
  }

  async function loadAdminPanel() {
    const wsSel = document.getElementById('adWorkspace');
    const membersList = document.getElementById('adMembers');
    const invitesList = document.getElementById('adInvites');
    const inviteForm = document.getElementById('adInviteForm');
    const inviteRoleSel = document.getElementById('adInviteRole');
    const auditList = document.getElementById('adAudit');
    const hint = document.getElementById('adHint');
    const reloadBtn = document.getElementById('adReload');
    if (!wsSel) return;

    let roles = [];

    async function fillRoles() {
      roles = await apiFetch('/api/workspaces/roles/');
      if (inviteRoleSel) {
        inviteRoleSel.innerHTML = '';
        (roles || []).forEach(r => inviteRoleSel.appendChild(el('option', { value: r.id }, r.name)));
      }
    }

    async function fillWorkspaces() {
      const wss = await apiFetch('/api/workspaces/');
      wsSel.innerHTML = '';
      (wss || []).forEach(w => wsSel.appendChild(el('option', { value: w.id }, `${w.name}`)));
      if (!wss || !wss.length) {
	        wsSel.innerHTML = '<option value="">нет воркспейсов</option>';
      }
    }

    function roleName(id) {
      const r = (roles || []).find(x => String(x.id) === String(id));
      return r ? r.name : `role #${id}`;
    }

    async function renderMembers(wsId) {
      if (!membersList) return;
      try {
        const members = await apiFetch(`/api/workspaces/${wsId}/members/`);
        membersList.innerHTML = '';
        (members || []).forEach(m => {
          const select = el('select', { class: 'input', style: 'max-width:180px' },
            (roles || []).map(r => el('option', { value: r.id, selected: String(r.id) === String(m.role_id) }, r.name))
          );
          const btn = el('button', { class: 'btn btn-ghost', type: 'button' }, 'сохранить');
          btn.onclick = async () => {
            try {
              await apiFetch(`/api/workspaces/${wsId}/members/${m.user_id}/`, { method: 'PATCH', body: JSON.stringify({ role_id: Number(select.value) }) });
              showToast('роль обновлена');
            } catch (e) { showToast(e.message, 'error'); }
          };
          membersList.appendChild(el('div', { class: 'list-item' }, [
            el('div', { class: 'avatar' }, String(m.user_id).slice(0,1)),
            el('div', { class: 'list-text' }, `user #${m.user_id}`),
            el('div', { class: 'badge badge-dim' }, roleName(m.role_id)),
            select,
            btn,
          ]));
        });
        if (!members || !members.length) membersList.appendChild(el('div', { class: 'muted' }, 'нет участников'));
      } catch (e) {
        membersList.innerHTML = '';
        membersList.appendChild(el('div', { class: 'muted' }, e.message));
      }
    }

    async function renderInvites(wsId) {
      if (!invitesList) return;
      try {
        const inv = await apiFetch(`/api/workspaces/${wsId}/invites/`);
        invitesList.innerHTML = '';
        (inv || []).forEach(i => {
          const link = `${window.location.origin}/api/workspaces/invites/${i.token}/accept/`;
          invitesList.appendChild(el('div', { class: 'list-item' }, [
            el('div', { class: 'pill' }, roleName(i.role_id)),
            el('div', { class: 'list-text' }, i.email || 'ссылка-приглашение'),
            el('a', { class: 'mono link', href: link, target: '_blank', rel: 'noreferrer' }, 'open'),
          ]));
        });
        if (!inv || !inv.length) invitesList.appendChild(el('div', { class: 'muted' }, 'инвайтов нет'));
      } catch (e) {
        invitesList.innerHTML = '';
        invitesList.appendChild(el('div', { class: 'muted' }, e.message));
      }
    }

    async function renderAudit(wsId) {
      if (!auditList) return;
      try {
        const a = await apiFetch(`/api/audit/?workspace_id=${wsId}`);
        auditList.innerHTML = '';
        (a || []).slice(0, 30).forEach(x => auditList.appendChild(el('div', { class: 'list-item' }, [
          el('div', { class: 'pill' }, fmtTime(x.created_at)),
          el('div', { class: 'list-text' }, `${x.entity_type}:${x.action}`),
        ])));
        if (!a || !a.length) auditList.appendChild(el('div', { class: 'muted' }, 'нет событий'));
      } catch (e) {
        auditList.innerHTML = '';
        auditList.appendChild(el('div', { class: 'muted' }, e.message));
      }
    }

    async function renderAll() {
      const wsId = wsSel.value;
      if (!wsId) {
        if (hint) hint.textContent = 'создай воркспейс, чтобы управлять ролями и приглашениями';
        return;
      }
      if (hint) hint.textContent = 'доступ: owner/admin воркспейса';
      await Promise.all([renderMembers(wsId), renderInvites(wsId), renderAudit(wsId)]);
    }

    await fillRoles();
    await fillWorkspaces();
    await renderAll();

    wsSel.onchange = renderAll;
    if (reloadBtn) reloadBtn.onclick = renderAll;
    if (inviteForm) {
      inviteForm.onsubmit = async (e) => {
        e.preventDefault();
        const wsId = wsSel.value;
        const fd = new FormData(inviteForm);
        const payload = {
          email: (fd.get('email') || '').toString().trim() || null,
          role_id: Number(fd.get('role_id')),
          expires_days: 7,
        };
        try {
          await apiFetch(`/api/workspaces/${wsId}/invites/`, { method: 'POST', body: JSON.stringify(payload) });
          showToast('инвайт создан');
          inviteForm.reset();
          await renderInvites(wsId);
        } catch (err) { showToast(err.message, 'error'); }
      };
    }
  }

  async function loadProjectDetail() {
    const pid = pageRoot ? pageRoot.dataset.projectId : null;
    if (!pid) return;
    try {
      const p = await apiFetch(`/api/projects/${pid}/`);
      const prKey = document.getElementById('prKey');
      const prName = document.getElementById('prName');
      const prDesc = document.getElementById('prDesc');
      if (prKey) prKey.textContent = p.key;
      if (prName) prName.textContent = p.name;
      if (prDesc) prDesc.textContent = p.description || '';

      const members = await apiFetch(`/api/projects/${pid}/members/`);
      const prMembers = document.getElementById('prMembers');
      if (prMembers) {
        prMembers.innerHTML = '';
        (members || []).forEach(m => prMembers.appendChild(el('div', { class: 'list-item' }, [
          el('div', { class: 'avatar' }, (m.user_username || `#${m.user_id}`).slice(0, 1)),
          el('div', { class: 'list-text' }, m.user_username || m.user_email || `user #${m.user_id}`),
          el('div', { class: 'badge badge-dim' }, m.role_code || `role #${m.role_id}`),
        ])));
      }

      const act = await apiFetch(`/api/audit/?project_id=${pid}`);
      const prActivity = document.getElementById('prActivity');
      if (prActivity) {
        prActivity.innerHTML = '';
        (act || []).slice(0, 15).forEach(a => prActivity.appendChild(el('div', { class: 'list-item' }, [
          el('div', { class: 'pill' }, fmtTime(a.created_at)),
          el('div', { class: 'list-text' }, `${a.entity_type}:${a.action}`),
        ])));
      }


// export buttons (browser-safe blob download)
const exportCsv = document.getElementById('exportCsv');
const exportXlsx = document.getElementById('exportXlsx');
const exportDocx = document.getElementById('exportDocx');
if (exportCsv) exportCsv.onclick = () => downloadFile(`/api/reports/export/?project_id=${pid}&days=365&format=csv`, 'report.csv')
  .catch(e => showToast(e.message || 'не удалось скачать', 'error'));
if (exportXlsx) exportXlsx.onclick = () => downloadFile(`/api/reports/export/?project_id=${pid}&days=365&format=xlsx`, 'report.xlsx')
  .catch(e => showToast(e.message || 'не удалось скачать', 'error'));
if (exportDocx) exportDocx.onclick = () => downloadFile(`/api/reports/export/?project_id=${pid}&days=365&format=docx`, 'report.docx')
  .catch(e => showToast(e.message || 'не удалось скачать', 'error'));
    } catch (e) { showToast(`project: ${e.message}`, 'error'); }
  }

  async function loadNotificationsPage() {
    const list = document.getElementById('notifList');
    if (!list) return;
    try {
      const items = await apiFetch('/api/notifications/');
      list.innerHTML = '';
      (items || []).forEach(n => {
        const text = (n.payload && (n.payload.title || n.payload.text)) ? (n.payload.title || n.payload.text) : (n.type_name || n.type_code || `type #${n.type_id}`);
        list.appendChild(el('div', { class: 'list-item' }, [
          el('div', { class: 'pill' }, n.is_read ? 'прочитано' : 'новое'),
          el('div', { class: 'list-text' }, text),
          el('div', { class: 'muted mono' }, fmtTime(n.created_at)),
        ]));
      });
      const btnAll = document.getElementById('markAllRead');
      if (btnAll) btnAll.onclick = async () => { await apiFetch('/api/notifications/mark-read/', { method: 'PATCH', body: JSON.stringify({}) }); refreshNotifBadge(); loadNotificationsPage(); };
    } catch (e) { showToast(e.message, 'error'); }
  }

  async function loadTasksList() {
    const tbody = document.querySelector('table.table tbody');
    const projectSel = document.getElementById('fltProject');
    const statusSel = document.getElementById('fltStatus');
    if (!tbody || !projectSel || !statusSel) return;

    async function fillProjects() {
      const projs = await apiFetch('/api/projects/');
      projectSel.innerHTML = '<option value="">проект</option>';
      (projs || []).forEach(p => projectSel.appendChild(el('option', { value: p.id }, p.key)));
    }

    async function fillStatuses(pid) {
      statusSel.innerHTML = '<option value="">статус</option>';
      if (!pid) return;
      const st = await apiFetch(`/api/tasks/statuses/?project_id=${pid}`);
      (st || []).sort((a, b) => a.position - b.position).forEach(s => statusSel.appendChild(el('option', { value: s.id }, s.name)));
    }

    function buildQueryFromUI() {
      const p = new URLSearchParams();
      const q = (document.getElementById('fltQ')?.value || '').trim();
      if (q) p.set('q', q);
      if (projectSel.value) p.set('project_id', projectSel.value);
      if (statusSel.value) p.set('status_id', statusSel.value);
      const pr = document.getElementById('fltPriority')?.value || '';
      if (pr) p.set('priority', pr);
      const due = document.getElementById('fltDue')?.value || '';
      if (due) p.set('due', due);
      return p;
    }

    async function loadRows(query) {
      const tasks = await apiFetch(`/api/tasks/?${query.toString()}`);
      tbody.innerHTML = '';
      (tasks || []).forEach(t => tbody.appendChild(el('tr', {}, [
        el('td', { class: 'mono' }, `#${t.id}`),
        el('td', {}, el('a', { class: 'link', href: `/tasks/${t.id}/` }, t.title)),
        el('td', {}, el('span', { class: 'badge badge-dim mono' }, t.project_key || String(t.project_id))),
        el('td', {}, el('span', { class: 'badge badge-dim' }, `P${t.priority}`)),
        el('td', {}, el('span', { class: 'badge badge-dim' }, t.status_name || String(t.status_id))),
        el('td', { class: 'mono' }, fmtDate(t.due_at)),
      ])));
      if (!tasks || !tasks.length) tbody.appendChild(el('tr', {}, el('td', { colSpan: 6, class: 'muted' }, 'ничего не найдено')));
    }

    await fillProjects();
    const initialPid = (new URLSearchParams(window.location.search)).get('project_id') || '';
    if (initialPid) {
      projectSel.value = initialPid;
      await fillStatuses(initialPid);
      const initialSid = (new URLSearchParams(window.location.search)).get('status_id') || '';
      if (initialSid) statusSel.value = initialSid;
    }

    const applyBtn = document.getElementById('applyFilters');
    if (applyBtn) applyBtn.onclick = async () => {
      const q = buildQueryFromUI();
      window.history.replaceState({}, '', `${window.location.pathname}?${q.toString()}`);
      await fillStatuses(projectSel.value);
      await loadRows(q);
    };

    await loadRows(new URLSearchParams(window.location.search));
    projectSel.onchange = async () => { await fillStatuses(projectSel.value); };
  }


  // -----------------------------
  // Kanban columns (statuses) management modal
  // -----------------------------
  async function openKanbanColumnsSettings(projectId, afterApply) {
    const pid = String(projectId || '').trim();
    if (!pid) return;

    let statuses;
    try {
      statuses = await apiFetch(`/api/tasks/statuses/?project_id=${pid}`);
    } catch (e) {
      showToast(e.message || 'ошибка загрузки колонок', 'error');
      return;
    }

    statuses = (statuses || []).sort((a, b) => (a.position - b.position) || (a.id - b.id));

    const state = {
      initialOrder: statuses.map(s => s.id),
      order: statuses.map(s => s.id),
      byId: new Map(statuses.map(s => [s.id, { ...s }]))
    };

    const wrap = el('div', {}, []);

    const addRow = el('div', { class: 'row', style: 'gap:10px; align-items:center; flex-wrap:wrap; margin-bottom:12px' }, []);
    const addName = el('input', { class: 'input', placeholder: 'название колонки', style: 'min-width:220px; flex:1' });
    const addDone = el('label', { class: 'check muted', style: 'gap:8px' }, [
      el('input', { type: 'checkbox' }),
      el('span', {}, 'это колонка "готово"')
    ]);
    const addBtn = el('button', { class: 'btn btn-primary', type: 'button' }, '+ добавить');
    addRow.appendChild(addName);
    addRow.appendChild(addDone);
    addRow.appendChild(addBtn);

    const list = el('div', { class: 'vstack', style: 'gap:10px' }, []);

    function swap(i, j) {
      const tmp = state.order[i];
      state.order[i] = state.order[j];
      state.order[j] = tmp;
    }

    function renderList() {
      list.innerHTML = '';
      state.order.forEach((id, idx) => {
        const s = state.byId.get(id);
        if (!s) return;

        const row = el('div', { class: 'row', style: 'gap:8px; align-items:center; flex-wrap:wrap' }, []);
        const drag = el('div', { class: 'pill mono', title: 'порядок', style: 'user-select:none' }, String(idx + 1));

        const name = el('input', { class: 'input', value: s.name || '', style: 'flex:1; min-width:220px' });
        name.addEventListener('input', () => { s.name = name.value; });

        const done = el('label', { class: 'check muted', style: 'gap:8px' }, [
          el('input', { type: 'checkbox', checked: !!s.is_done }),
          el('span', {}, 'готово')
        ]);
        qs('input', done).addEventListener('change', () => { s.is_done = qs('input', done).checked; });

        const up = el('button', { class: 'icon-btn', type: 'button', title: 'вверх' }, '↑');
        up.onclick = () => { if (idx <= 0) return; swap(idx, idx - 1); renderList(); };

        const down = el('button', { class: 'icon-btn', type: 'button', title: 'вниз' }, '↓');
        down.onclick = () => { if (idx >= state.order.length - 1) return; swap(idx, idx + 1); renderList(); };

        const del = el('button', { class: 'icon-btn', type: 'button', title: 'удалить' }, '🗑');
        del.onclick = async () => {
          if (!confirm(`удалить колонку "${s.name}"?`)) return;
          try {
            await apiFetch(`/api/tasks/statuses/${s.id}/`, { method: 'DELETE' });
            state.byId.delete(s.id);
            state.order = state.order.filter(x => x !== s.id);
            renderList();
            showToast('колонка удалена');
            if (typeof afterApply === 'function') await afterApply();
          } catch (e) {
            showToast(e.message || 'не удалось удалить колонку (возможно, в ней есть задачи)', 'error');
          }
        };

        row.appendChild(drag);
        row.appendChild(name);
        row.appendChild(done);
        row.appendChild(up);
        row.appendChild(down);
        row.appendChild(del);
        list.appendChild(row);
      });

      if (!state.order.length) list.appendChild(el('div', { class: 'muted' }, 'колонок нет'));
    }

    addBtn.onclick = async () => {
      const nm = (addName.value || '').trim();
      if (!nm) return showToast('введите название колонки', 'error');
      try {
        const created = await apiFetch('/api/tasks/statuses/', {
          method: 'POST',
          body: JSON.stringify({ project_id: Number(pid), name: nm, is_done: qs('input', addDone).checked })
        });
        state.byId.set(created.id, { ...created });
        state.order.push(created.id);
        addName.value = '';
        qs('input', addDone).checked = false;
        renderList();
        showToast('колонка добавлена');
        if (typeof afterApply === 'function') await afterApply();
      } catch (e) {
        showToast(e.message || 'не удалось добавить колонку', 'error');
      }
    };

    renderList();

    wrap.appendChild(addRow);
    wrap.appendChild(list);

    const btnCancel = el('button', { class: 'btn btn-ghost', type: 'button' }, 'закрыть');
    btnCancel.onclick = modalClose;

    const btnSave = el('button', { class: 'btn btn-primary', type: 'button' }, 'сохранить');
    btnSave.onclick = async () => {
      try {
        btnSave.disabled = true;

        for (const id of state.order) {
          const s = state.byId.get(id);
          if (!s) continue;
          const nm = (s.name || '').trim();
          if (!nm) {
            showToast('название колонки не может быть пустым', 'error');
            return;
          }
          await apiFetch(`/api/tasks/statuses/${id}/`, { method: 'PATCH', body: JSON.stringify({ name: nm, is_done: !!s.is_done }) });
        }

        const same = state.initialOrder.length === state.order.length && state.initialOrder.every((v, i) => v === state.order[i]);
        if (!same) {
          await apiFetch('/api/tasks/statuses/reorder/', { method: 'POST', body: JSON.stringify({ project_id: Number(pid), ids: state.order }) });
        }

        showToast('сохранено');
        modalClose();
        if (typeof afterApply === 'function') await afterApply();
      } catch (e) {
        showToast(e.message || 'ошибка сохранения', 'error');
      } finally {
        btnSave.disabled = false;
      }
    };

    modalOpen('колонки канбана', wrap, [btnCancel, btnSave]);
  }

  async function loadKanban() {
    const board = document.getElementById('kanbanBoard');
    const projSel = document.getElementById('kanbanProject');
    if (!board || !projSel) return;

    async function fillProjects() {
      const projs = await apiFetch('/api/projects/');
      projSel.innerHTML = '';
      (projs || []).forEach(p => projSel.appendChild(el('option', { value: p.id }, `${p.key} — ${p.name}`)));
      const qs = new URLSearchParams(window.location.search);
      if (qs.get('project_id')) projSel.value = qs.get('project_id');
      if (!projSel.value && projs && projs.length) projSel.value = String(projs[0].id);
    }

    function initDnD() {
      const cards = board.querySelectorAll('[data-card]');
      const zones = board.querySelectorAll('[data-dropzone]');
      let dragged = null;

      cards.forEach(card => {
        card.addEventListener('dragstart', (e) => { dragged = card; card.style.opacity = '0.6'; e.dataTransfer.effectAllowed = 'move'; });
        card.addEventListener('dragend', () => { dragged = null; card.style.opacity = '1'; });
      });

      zones.forEach(zone => {
        zone.addEventListener('dragover', (e) => { e.preventDefault(); });
        zone.addEventListener('drop', async (e) => {
          e.preventDefault();
          if (!dragged) return;
          const taskId = dragged.getAttribute('data-task-id');
          const statusId = zone.getAttribute('data-status-id');
          zone.appendChild(dragged);
          try {
            await apiFetch(`/api/tasks/${taskId}/change-status/`, { method: 'PATCH', body: JSON.stringify({ status_id: Number(statusId) }) });
            refreshNotifBadge();
          } catch (err) { showToast(err.message, 'error'); }
        });
      });
    }

    async function render() {
      const pid = projSel.value;
      const statuses = await apiFetch(`/api/tasks/statuses/?project_id=${pid}`);
      const tasks = await apiFetch(`/api/tasks/?project_id=${pid}`);

      board.innerHTML = '';
      (statuses || []).sort((a, b) => a.position - b.position).forEach(s => {
        const zone = el('div', { class: 'kanban-body', 'data-dropzone': '1', 'data-status-id': String(s.id) }, []);
        (tasks || []).filter(t => t.status_id === s.id).forEach(t => zone.appendChild(el('div', { class: 'kanban-card', draggable: true, 'data-card': '1', 'data-task-id': String(t.id) }, [
          el('div', { class: 'kanban-card-title' }, t.title),
          el('div', { class: 'kanban-card-meta' }, [el('span', { class: 'badge badge-dim' }, `P${t.priority}`), el('span', { class: 'mono' }, `#${t.id}`)]),
        ])));
        board.appendChild(el('div', { class: 'kanban-col glass' }, [
          el('div', { class: 'kanban-head' }, [el('div', { class: 'kanban-title' }, s.name), el('div', { class: 'kanban-count' }, String((tasks || []).filter(t => t.status_id === s.id).length))]),
          zone,
        ]));
      });
      initDnD();
    }

    await fillProjects();
    await render();
    const reloadBtn = document.getElementById('kanbanReload');
    if (reloadBtn) reloadBtn.onclick = render;
    const settingsBtn = document.getElementById('kanbanSettings');
    if (settingsBtn) settingsBtn.onclick = () => openKanbanColumnsSettings(projSel.value, render);
    projSel.onchange = async () => {
      const qs = new URLSearchParams(window.location.search);
      qs.set('project_id', projSel.value);
      window.history.replaceState({}, '', `${window.location.pathname}?${qs.toString()}`);
      await render();
    };
  }

  async function loadTaskCreate() {
    const form = document.getElementById('taskCreateForm');
    if (!form) return;

    const tmplSel = document.getElementById('tmplSelect');
    const projectSel = document.getElementById('taskProject');
    const statusSel = document.getElementById('taskStatus');
    const assigneeSel = document.getElementById('taskAssignee');

    const projects = await apiFetch('/api/projects/');
    projectSel.innerHTML = '';
    (projects || []).forEach(p => projectSel.appendChild(el('option', { value: p.id }, `${p.key} — ${p.name}`)));
    if (projects && projects.length) projectSel.value = String(projects[0].id);

    async function fillStatuses() {
      statusSel.innerHTML = '';
      const st = await apiFetch(`/api/tasks/statuses/?project_id=${projectSel.value}`);
      (st || []).sort((a, b) => a.position - b.position).forEach(s => statusSel.appendChild(el('option', { value: s.id }, s.name)));
    }

    async function fillAssignees() {
      if (!assigneeSel) return;
      assigneeSel.innerHTML = '<option value="">исполнитель</option>';
      try {
        const members = await apiFetch(`/api/projects/${projectSel.value}/members/`);
        (members || []).forEach(m => assigneeSel.appendChild(el('option', { value: m.user_id }, m.user_username || m.user_email || `user #${m.user_id}`)));
      } catch { /* ignore */ }
    }

    async function fillTemplates() {
      if (!tmplSel) return;
      tmplSel.innerHTML = '<option value="">— без шаблона —</option>';
      try {
        const tpls = await apiFetch(`/api/tasks/templates/?project_id=${projectSel.value}`);
        (tpls || []).forEach(tp => tmplSel.appendChild(el('option', { value: tp.id }, tp.name)));
      } catch { /* ignore */ }
    }

    async function applyTemplate(templateId) {
      if (!templateId) return;
      try {
        const tp = await apiFetch(`/api/tasks/templates/${templateId}/`);
        if (tp.title) document.getElementById('taskTitleInput').value = tp.title;
        if (tp.description != null) document.getElementById('taskDescInput').value = tp.description || '';
        if (tp.priority) document.getElementById('taskPriority').value = String(tp.priority);
        if (tp.due_days != null) {
          const d = new Date();
          d.setDate(d.getDate() + Number(tp.due_days || 0));
          const y = d.getFullYear();
          const m = String(d.getMonth() + 1).padStart(2, '0');
          const day = String(d.getDate()).padStart(2, '0');
          const inp = document.getElementById('taskDue');
          if (inp) inp.value = `${y}-${m}-${day}`;
        }
        showToast(t('template_applied'));
      } catch (e) {
        showToast(e.message || 'template error', 'error');
      }
    }

    await fillStatuses();
    await fillAssignees();
    await fillTemplates();
    projectSel.onchange = async () => { await fillStatuses(); await fillAssignees(); await fillTemplates(); if (tmplSel) tmplSel.value = ''; };
    if (tmplSel) tmplSel.onchange = async () => { await applyTemplate(tmplSel.value); };

    form.onsubmit = async (e) => {
      e.preventDefault();
      const title = (document.getElementById('taskTitleInput')?.value || '').trim();
      if (!title) return showToast(t('required_title'), 'error');

      const payload = {
        project_id: Number(projectSel.value),
        status_id: Number(statusSel.value),
        title,
        description: (document.getElementById('taskDescInput')?.value || '').trim(),
        priority: Number(document.getElementById('taskPriority')?.value || 2),
      };
      const due = document.getElementById('taskDue')?.value;
      if (due) payload.due_at = new Date(due).toISOString();
      if (assigneeSel && assigneeSel.value) payload.assignee_id = Number(assigneeSel.value);

      try {
        const created = await apiFetch('/api/tasks/', { method: 'POST', body: JSON.stringify(payload) });
        showToast(t('task_created'));
        window.location.href = `/tasks/${created.id}/`;
      } catch (err) { showToast(err.message, 'error'); }
    };
  }

  async function loadTaskDetail() {
    const tid = pageRoot ? pageRoot.dataset.taskId : null;
    if (!tid) return;

    try {
      const t = await apiFetch(`/api/tasks/${tid}/`);
      if (document.getElementById('taskMeta')) document.getElementById('taskMeta').textContent = `${t('task')} #${t.id} · ${t.project_key || (t('project') + ' ' + t.project_id)}`;
      if (document.getElementById('taskTitle')) document.getElementById('taskTitle').textContent = t.title;
      if (document.getElementById('taskStatus')) document.getElementById('taskStatus').textContent = t.status_name || String(t.status_id);
      if (document.getElementById('taskPriority')) document.getElementById('taskPriority').textContent = `P${t.priority}`;
      if (document.getElementById('taskDue')) document.getElementById('taskDue').textContent = fmtDate(t.due_at);
      if (document.getElementById('taskDesc')) document.getElementById('taskDesc').textContent = t.description || '';

      // checklist
      const clRoot = document.getElementById('taskChecklist');
      if (clRoot) {
        const cl = await apiFetch(`/api/tasks/checklist/?task_id=${tid}`);
        clRoot.innerHTML = '';
        (cl || []).sort((a, b) => a.position - b.position).forEach(i => {
          const row = el('label', { class: 'check' }, [el('input', { type: 'checkbox', checked: !!i.is_done }), el('span', {}, i.content)]);
          qs('input', row).onchange = async () => {
            try { await apiFetch(`/api/tasks/checklist/${i.id}/`, { method: 'PATCH', body: JSON.stringify({ is_done: qs('input', row).checked }) }); }
            catch (e) { showToast(e.message, 'error'); }
          };
          clRoot.appendChild(row);
        });
        if (!clRoot.children.length) clRoot.appendChild(el('div', { class: 'muted' }, 'чек-лист пуст'));
      }

      async function loadComments() {
        const list = document.getElementById('taskComments');
        if (!list) return;
        const comments = await apiFetch(`/api/tasks/comments/?task_id=${tid}`);
        list.innerHTML = '';
        (comments || []).forEach(c => list.appendChild(el('div', { class: 'comment' }, [
          el('div', { class: 'comment-head' }, [el('div', { class: 'badge badge-dim' }, c.author_username || `user #${c.author_id}`), el('div', { class: 'muted mono' }, fmtTime(c.created_at))]),
          el('div', { class: 'comment-body' }, c.body),
        ])));
        if (!comments || !comments.length) list.appendChild(el('div', { class: 'muted' }, 'пока нет комментариев'));
      }

      await loadComments();

      const sendBtn = document.getElementById('commentSend');
      const input = document.getElementById('commentInput');
      if (sendBtn && input) {
        sendBtn.onclick = async () => {
          const body = (input.value || '').trim();
          if (!body) return;
          try {
            await apiFetch('/api/tasks/comments/', { method: 'POST', body: JSON.stringify({ task_id: Number(tid), body }) });
            input.value = '';
            await loadComments();
          } catch (e) { showToast(e.message, 'error'); }
        };
      }
    } catch (e) { showToast(e.message, 'error'); }
  }

  async function loadSearch() {
    const q = pageRoot ? (pageRoot.dataset.query || '') : '';
    if (!q) return;
    try {
      const r = await apiFetch(`/api/reports/search/?q=${encodeURIComponent(q)}`);
      const pr = document.getElementById('searchProjects');
      const tk = document.getElementById('searchTasks');
      const ms = document.getElementById('searchMessages');
      if (pr) pr.innerHTML = '';
      if (tk) tk.innerHTML = '';
      if (ms) ms.innerHTML = '';

      (r.projects || []).forEach(p => pr && pr.appendChild(el('div', { class: 'list-item' }, [
        el('div', { class: 'badge badge-dim mono' }, p.key),
        el('div', { class: 'list-text' }, p.name),
        el('a', { class: 'link', href: `/projects/${p.id}/` }, 'open'),
      ])));

      (r.tasks || []).forEach(t => tk && tk.appendChild(el('div', { class: 'list-item' }, [
        el('div', { class: 'pill' }, `#${t.id}`),
        el('div', { class: 'list-text' }, t.title),
        el('a', { class: 'link', href: `/tasks/${t.id}/` }, 'open'),
      ])));

      (r.messages || []).forEach(m => ms && ms.appendChild(el('div', { class: 'list-item' }, [
        el('div', { class: 'badge badge-dim' }, m.sender),
        el('div', { class: 'list-text' }, m.body),
        el('a', { class: 'link', href: `/messages/?chat=${m.chat_id}` }, 'open'),
      ])));

      if (pr && (!r.projects || !r.projects.length)) pr.appendChild(el('div', { class: 'muted' }, 'нет проектов'));
      if (tk && (!r.tasks || !r.tasks.length)) tk.appendChild(el('div', { class: 'muted' }, 'нет задач'));
      if (ms && (!r.messages || !r.messages.length)) ms.appendChild(el('div', { class: 'muted' }, 'нет сообщений'));
    } catch (e) { showToast(e.message, 'error'); }
  }

  async function loadAnalytics() {
    const projectSel = document.getElementById('anaProject');
    const daysSel = document.getElementById('anaDays');
    const reloadBtn = document.getElementById('anaReload');
    const toggleAdvBtn = document.getElementById('anaToggleAdvanced');
    const adv = document.getElementById('anaAdvanced');

    const expDocx = document.getElementById('anaExportDocx');
    const expXlsx = document.getElementById('anaExportXlsx');
    const expCsv = document.getElementById('anaExportCsv');

    const cards = document.getElementById('anaCards');
    const tbl = document.getElementById('anaProjectsTable');

    // base charts
    const chStatus = document.getElementById('chStatus');
    const chPriority = document.getElementById('chPriority');
    const chByProject = document.getElementById('chByProject');
    const chProgressDonut = document.getElementById('chProgressDonut');
    const chOverdueDonut = document.getElementById('chOverdueDonut');
    const chFlow = document.getElementById('chFlow');
    const chMsgs = document.getElementById('chMsgs');

    // advanced charts
    const chWip = document.getElementById('chWip');
    const chThroughput = document.getElementById('chThroughput');
    const chBurndown = document.getElementById('chBurndown');
    const chBurnup = document.getElementById('chBurnup');
    const chCumulative = document.getElementById('chCumulative');
    const chSla = document.getElementById('chSla');
    const chDueBuckets = document.getElementById('chDueBuckets');
    const chTags = document.getElementById('chTags');
    const chOpenAssignee = document.getElementById('chOpenAssignee');
    const chDoneAssignee = document.getElementById('chDoneAssignee');
    const chLeadHist = document.getElementById('chLeadHist');
    const chCycleHist = document.getElementById('chCycleHist');
    const chCreatedWd = document.getElementById('chCreatedWd');
    const chDoneWd = document.getElementById('chDoneWd');
    const chMsgHour = document.getElementById('chMsgHour');
    const chMsgHeat = document.getElementById('chMsgHeat');

    if (!projectSel || !daysSel || !cards) return;

    async function fillProjects() {
      const projects = await apiFetch('/api/projects/');
      projectSel.innerHTML = '';
      projectSel.appendChild(el('option', { value: '' }, 'все проекты'));
      (projects || []).forEach(p => projectSel.appendChild(el('option', { value: String(p.id) }, `${p.key} — ${p.name}`)));
    }

    function setCards(summary, charts) {
      const total = summary?.total_tasks ?? 0;
      const done = summary?.done_tasks ?? 0;
      const overdue = summary?.overdue_tasks ?? 0;
      const msgs = (charts?.messages_daily || []).reduce((a, x) => a + (x.count || 0), 0);
      const vals = [total, done, overdue, msgs];
      const els = cards.querySelectorAll('.card-value');
      els.forEach((e, i) => { e.textContent = String(vals[i] ?? 0); });
    }

    function setProjectTable(projects) {
      if (!tbl) return;
      const body = tbl.querySelector('tbody');
      body.innerHTML = '';
      if (!projects || !projects.length) {
        body.appendChild(el('tr', {}, el('td', { class: 'muted', colSpan: 4 }, 'нет данных')));
        return;
      }
      projects.forEach(p => {
        const pct = p.total ? Math.round((p.done * 100) / p.total) : 0;
        body.appendChild(el('tr', {}, [
          el('td', {}, `${p.key} — ${p.name}`),
          el('td', { class: 'mono' }, String(p.done)),
          el('td', { class: 'mono' }, String(p.total)),
          el('td', { class: 'mono' }, `${pct}%`),
        ]));
      });
    }

    function buildQS() {
      const pid = projectSel.value;
      const days = daysSel.value || '14';
      const qs = new URLSearchParams();
      if (pid) qs.set('project_id', pid);
      qs.set('days', days);
      return qs;
    }

    async function triggerExport(fmt) {
      const qs = buildQS();
      fmt = normalizeExportFormat(fmt);
      qs.set('format', fmt);
      const url = `/api/reports/export/?${qs.toString()}`;
      try {
        await downloadFile(url, `report.${fmt}`);
      } catch (e) {
        showToast(e.message || 'не удалось скачать файл', 'error');
      }
    }

    async function render() {
      const qs = buildQS();
      const [summary, charts] = await Promise.all([
        apiFetch(`/api/reports/summary/?${qs.toString()}`),
        apiFetch(`/api/reports/charts/?${qs.toString()}`),
      ]);

      setCards(summary, charts);
      setProjectTable(charts.projects);

      // base
      drawBarChart(chStatus, (charts.tasks_by_status || []).map(x => x.label), (charts.tasks_by_status || []).map(x => x.value));
      drawBarChart(chPriority, (charts.tasks_by_priority || []).map(x => x.label), (charts.tasks_by_priority || []).map(x => x.value));
      drawBarChart(chByProject, (charts.tasks_by_project || []).map(x => x.label), (charts.tasks_by_project || []).map(x => x.value));

      const total = summary?.total_tasks ?? 0;
      const done = summary?.done_tasks ?? 0;
      const overdue = summary?.overdue_tasks ?? 0;
      const open = Math.max(0, total - done);
      drawDonutChart(chProgressDonut, done, Math.max(1, total), 'выполнено', `${done}/${total}`);
      drawDonutChart(chOverdueDonut, overdue, Math.max(1, open), 'просрочено', `${overdue}/${open}`);

      drawLineChart(chFlow, [
        { label: 'created', points: charts.created_daily || [] },
        { label: 'done', points: charts.completed_daily || [] },
        { label: 'overdue', points: charts.overdue_daily || [] },
      ]);
      drawLineChart(chMsgs, [
        { label: 'messages', points: charts.messages_daily || [] },
      ]);

      // advanced (render even if hidden, it is cheap)
      drawLineChart(chWip, [{ label: 'wip', points: charts.wip_daily || [] }]);
      drawLineChart(chThroughput, [{ label: 'throughput', points: charts.throughput_weekly || [] }]);

      drawLineChart(chBurndown, [
        { label: 'remaining', points: charts.burndown_remaining || [] },
        { label: 'ideal', points: charts.burndown_ideal || [] },
      ]);

      drawLineChart(chBurnup, [
        { label: 'done', points: charts.burnup_done || [] },
        { label: 'scope', points: charts.burnup_scope || [] },
      ]);

      drawLineChart(chCumulative, [
        { label: 'created', points: charts.cumulative_created_daily || [] },
        { label: 'done', points: charts.cumulative_done_daily || [] },
      ]);

      // sla weekly is % in count
      drawLineChart(chSla, [{ label: 'sla%', points: (charts.sla_weekly || []).map(p => ({ day: p.day, count: p.count })) }]);

      const db = charts.due_buckets || {};
      const dbLabels = ['overdue','today','in_1_3','in_4_7','in_8_14','in_15_plus','no_due'];
      const dbPretty = ['overdue','today','1-3','4-7','8-14','15+','none'];
      drawBarChart(chDueBuckets, dbPretty, dbLabels.map(k => Number(db[k] || 0)));

      drawBarChart(chTags, (charts.tasks_by_tag || []).map(x => x.label), (charts.tasks_by_tag || []).map(x => x.value));
      drawBarChart(chOpenAssignee, (charts.open_by_assignee || []).map(x => x.label), (charts.open_by_assignee || []).map(x => x.value));
      drawBarChart(chDoneAssignee, (charts.done_by_assignee || []).map(x => x.label), (charts.done_by_assignee || []).map(x => x.value));

      drawBarChart(chLeadHist, (charts.lead_time_hist || []).map(x => x.label), (charts.lead_time_hist || []).map(x => x.value));
      drawBarChart(chCycleHist, (charts.cycle_time_hist || []).map(x => x.label), (charts.cycle_time_hist || []).map(x => x.value));

      drawBarChart(chCreatedWd, (charts.created_by_weekday || []).map(x => x.label), (charts.created_by_weekday || []).map(x => x.value));
      drawBarChart(chDoneWd, (charts.completed_by_weekday || []).map(x => x.label), (charts.completed_by_weekday || []).map(x => x.value));

      drawBarChart(chMsgHour, (charts.messages_by_hour || []).map(x => x.label), (charts.messages_by_hour || []).map(x => x.value));
      drawHeatmapChart(chMsgHeat, charts.messages_heatmap || []);
    }

    await fillProjects();
    await render();

    if (reloadBtn) reloadBtn.onclick = render;
    projectSel.onchange = render;
    daysSel.onchange = render;

    if (toggleAdvBtn && adv) {
      toggleAdvBtn.onclick = () => {
        adv.hidden = !adv.hidden;
        toggleAdvBtn.textContent = adv.hidden ? 'расширенные' : 'скрыть';
      };
    }

    if (expDocx) expDocx.onclick = () => triggerExport('docx');
    if (expXlsx) expXlsx.onclick = () => triggerExport('xlsx');
    if (expCsv) expCsv.onclick = () => triggerExport('csv');
  }

  async function loadSettings() {
    const form = document.getElementById('settingsForm') || document.querySelector('form');
    if (!form) return;
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const fd = new FormData(form);
      const payload = {};
      fd.forEach((v, k) => { payload[k] = v; });
      ['compact_mode', 'enable_glow', 'notify_chat', 'notify_tasks', 'notify_mentions'].forEach(k => {
        const elc = form.querySelector(`input[name="${k}"]`);
        if (elc) payload[k] = !!elc.checked;
      });
      try {
        await apiFetch('/api/auth/me/', { method: 'PATCH', body: JSON.stringify(payload) });
        showToast('настройки сохранены');
        window.location.reload();
      } catch (err) { showToast(err.message, 'error'); }
    });
  }

  (async function () {
    if (!page) return;
    if (page === 'dashboard') await loadDashboard();
    if (page === 'projects-list') await loadProjectsList();
    if (page === 'project-detail') await loadProjectDetail();
    if (page === 'notifications') await loadNotificationsPage();
    if (page === 'tasks-list') await loadTasksList();
    if (page === 'tasks-kanban') await loadKanban();
    if (page === 'task-create') await loadTaskCreate();
    if (page === 'task-detail') await loadTaskDetail();
    if (page === 'search') await loadSearch();
    if (page === 'analytics') await loadAnalytics();
    if (page === 'settings') await loadSettings();
    if (page === 'calendar') await loadCalendar();
    if (page === 'profile') await loadProfile();
    if (page === 'admin-panel') await loadAdminPanel();
  })();
})();
