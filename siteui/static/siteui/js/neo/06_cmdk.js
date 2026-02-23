(function () {
  const NEO = window.NEO || (window.NEO = {});
  const { el, apiFetch, fmtDate, fmtTime } = NEO;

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

  // Export
  NEO.initFocusMode = initFocusMode;
  NEO.initCmdk = initCmdk;
})();
