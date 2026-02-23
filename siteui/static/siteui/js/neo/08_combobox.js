(function () {
  // Custom combobox (progressive enhancement for <select>)
  // Fixes:
  // - dropdown clipping inside .card (overflow:hidden) and other containers
  // - z-index conflicts (dropdown now portals to <body>)

  const NEO = window.NEO || (window.NEO = {});
  const { el } = NEO;

  // Keep only one open at a time
  const OPEN = { wrap: null, menu: null, btn: null, cleanup: null };

  function _getMenu(wrap) {
    return (wrap && wrap.__neoMenu) || null;
  }

  function _closeOpen() {
    if (!OPEN.wrap) return;
    const wrap = OPEN.wrap;
    const btn = OPEN.btn || (wrap && wrap.querySelector && wrap.querySelector('.neo-combo-btn'));
    const menu = OPEN.menu || _getMenu(wrap);

    OPEN.wrap = null;
    OPEN.menu = null;
    OPEN.btn = null;

    if (OPEN.cleanup) {
      try { OPEN.cleanup(); } catch (_) {}
      OPEN.cleanup = null;
    }

    if (btn) btn.setAttribute('aria-expanded', 'false');
    if (menu) {
      menu.hidden = true;
      menu.classList.remove('open');
    }
  }

  function _isExcluded(sel) {
    if (!sel || sel.tagName !== 'SELECT') return true;
    if (sel.classList.contains('lang-select')) return true;
    if (sel.dataset.neoNative === '1') return true;
    if (sel.closest && sel.closest('[data-neo-native="1"]')) return true;
    return false;
  }

  function _selectedText(selectEl) {
    const opt = selectEl.options[selectEl.selectedIndex];
    if (opt && typeof opt.text === 'string') return opt.text;
    return '';
  }

  function _applyMenuSizing(wrap) {
    const menu = _getMenu(wrap);
    const btn = wrap && wrap.querySelector && wrap.querySelector('.neo-combo-btn');
    if (!menu || !btn) return;

    const r = btn.getBoundingClientRect();
    const vw = Math.max(320, window.innerWidth || 0);
    const vh = Math.max(320, window.innerHeight || 0);

    // Clamp width within viewport
    const maxW = Math.max(220, vw - 16);
    const width = Math.min(Math.max(180, Math.round(r.width)), maxW);

    // Decide direction
    const spaceBelow = vh - r.bottom - 12;
    const spaceAbove = r.top - 12;
    const openUp = spaceBelow < 220 && spaceAbove > spaceBelow;

    // Left clamp
    const left = Math.round(Math.max(8, Math.min(r.left, vw - width - 8)));

    menu.style.width = width + 'px';
    menu.style.left = left + 'px';

    // Reset anchors
    menu.style.top = '';
    menu.style.bottom = '';

    let avail = spaceBelow;
    if (openUp) {
      // Anchor above the button
      const bottom = Math.round(vh - r.top + 8);
      menu.style.bottom = bottom + 'px';
      avail = spaceAbove;
    } else {
      const top = Math.round(r.bottom + 8);
      menu.style.top = top + 'px';
      avail = spaceBelow;
    }

    // Height budget (do not exceed available space)
    const maxH = Math.max(120, Math.min(420, Math.floor(avail)));
    menu.style.maxHeight = maxH + 'px';

    // Options height budget (minus padding + optional search)
    const searchWrap = menu.querySelector('.neo-combo-search');
    let sh = 0;
    if (searchWrap && !searchWrap.hidden) {
      // measure if possible
      try {
        sh = Math.ceil(searchWrap.getBoundingClientRect().height) + 8;
      } catch (_) {
        sh = 44;
      }
    }
    const optMax = Math.max(96, maxH - sh - 22);
    menu.style.setProperty('--neo-combo-options-maxh', optMax + 'px');
  }

  function _buildOptions(selectEl, wrap) {
    const menu = _getMenu(wrap);
    const list = menu && menu.querySelector('.neo-combo-options');
    if (!list) return;
    list.innerHTML = '';

    const frag = document.createDocumentFragment();
    const selectedValue = String(selectEl.value ?? '');

    for (const opt of Array.from(selectEl.options || [])) {
      const value = String(opt.value ?? '');
      const text = String(opt.text ?? '');
      const item = document.createElement('div');
      item.className = 'neo-combo-opt';
      item.setAttribute('role', 'option');
      item.setAttribute('data-value', value);
      item.textContent = text;

      if (opt.disabled) {
        item.classList.add('is-disabled');
        item.setAttribute('aria-disabled', 'true');
      }
      if (value === selectedValue) {
        item.classList.add('is-selected');
        item.setAttribute('aria-selected', 'true');
      } else {
        item.setAttribute('aria-selected', 'false');
      }
      frag.appendChild(item);
    }
    list.appendChild(frag);

    // Enable search if many options or explicit flag
    const searchWrap = menu.querySelector('.neo-combo-search');
    const needsSearch = selectEl.dataset.search === '1' || (selectEl.options && selectEl.options.length >= 9);
    if (searchWrap) searchWrap.hidden = !needsSearch;
    if (needsSearch) {
      const inp = menu.querySelector('.neo-combo-search input');
      if (inp) inp.value = '';
    }
  }

  function _syncFromSelect(selectEl, wrap) {
    const valueEl = wrap.querySelector('.neo-combo-value');
    const btn = wrap.querySelector('.neo-combo-btn');
    if (valueEl) valueEl.textContent = _selectedText(selectEl) || (selectEl.dataset.placeholder || '—');
    if (btn) btn.disabled = !!selectEl.disabled;

    const menu = _getMenu(wrap);
    const selectedValue = String(selectEl.value ?? '');
    const items = menu ? menu.querySelectorAll('.neo-combo-opt') : [];
    items.forEach((it) => {
      const isSel = it.getAttribute('data-value') === selectedValue;
      it.classList.toggle('is-selected', isSel);
      it.setAttribute('aria-selected', isSel ? 'true' : 'false');
    });
  }

  function _filterOptions(menu, q) {
    const query = String(q || '').trim().toLowerCase();
    const items = menu.querySelectorAll('.neo-combo-opt');
    items.forEach((it) => {
      if (!query) {
        it.hidden = false;
        return;
      }
      const text = (it.textContent || '').toLowerCase();
      it.hidden = !text.includes(query);
    });
  }

  function _focusFirstVisible(menu) {
    const items = Array.from(menu.querySelectorAll('.neo-combo-opt')).filter(i => !i.hidden && !i.classList.contains('is-disabled'));
    if (!items.length) return;
    items[0].focus?.();
  }

  function _open(wrap) {
    if (!wrap) return;
    const menu = _getMenu(wrap);
    const btn = wrap.querySelector('.neo-combo-btn');
    if (!menu || !btn) return;

    if (OPEN.wrap && OPEN.wrap !== wrap) _closeOpen();

    OPEN.wrap = wrap;
    OPEN.menu = menu;
    OPEN.btn = btn;

    btn.setAttribute('aria-expanded', 'true');
    menu.hidden = false;
    menu.classList.add('open');

    _applyMenuSizing(wrap);

    // Reposition on scroll/resize (capture scroll from any container)
    const onPos = () => {
      if (OPEN.wrap === wrap) _applyMenuSizing(wrap);
    };
    window.addEventListener('resize', onPos);
    window.addEventListener('scroll', onPos, true);
    OPEN.cleanup = () => {
      window.removeEventListener('resize', onPos);
      window.removeEventListener('scroll', onPos, true);
    };

    // If search visible -> focus it, else focus selected or first
    const searchWrap = menu.querySelector('.neo-combo-search');
    const searchInp = menu.querySelector('.neo-combo-search input');
    if (searchWrap && !searchWrap.hidden && searchInp) {
      searchInp.focus();
      return;
    }
    const selected = menu.querySelector('.neo-combo-opt.is-selected:not(.is-disabled)');
    if (selected && selected.focus) selected.focus();
    else _focusFirstVisible(menu);

    // Second pass sizing (after fonts/layout)
    requestAnimationFrame(() => {
      if (OPEN.wrap === wrap) _applyMenuSizing(wrap);
    });
  }

  function _toggle(wrap) {
    const menu = _getMenu(wrap);
    if (!menu) return;
    if (menu.hidden) _open(wrap);
    else _closeOpen();
  }

  function enhanceSelect(selectEl) {
    if (!selectEl || selectEl.dataset.neoEnhanced === '1') return;
    if (_isExcluded(selectEl)) return;
    if (selectEl.multiple) return; // not supported

    // Wrap structure
    const id = selectEl.id || ('neoSel_' + Math.random().toString(36).slice(2, 9));
    if (!selectEl.id) selectEl.id = id;

    const wrap = el('div', { class: 'neo-combo', 'data-for': id });

    // Preserve inline sizing
    const inlineStyle = selectEl.getAttribute('style');
    if (inlineStyle) {
      wrap.setAttribute('style', inlineStyle);
      selectEl.removeAttribute('style');
    }

    const btn = el('button', {
      class: 'neo-combo-btn',
      type: 'button',
      role: 'combobox',
      'aria-haspopup': 'listbox',
      'aria-expanded': 'false',
      'aria-controls': id + '__list',
    }, [
      el('span', { class: 'neo-combo-value' }, _selectedText(selectEl) || (selectEl.dataset.placeholder || '—')),
      el('span', { class: 'neo-combo-arrow', 'aria-hidden': 'true' }, '▾'),
    ]);

    const search = el('div', { class: 'neo-combo-search', hidden: true },
      el('input', { class: 'input', type: 'text', placeholder: 'поиск…', autocomplete: 'off' })
    );
    const options = el('div', { class: 'neo-combo-options', id: id + '__list', role: 'listbox', tabindex: '-1' });

    // Portal menu (append to body to avoid clipping)
    const menu = el('div', { class: 'neo-combo-menu neo-combo-portal', hidden: true, 'data-owner': id }, [search, options]);
    document.body.appendChild(menu);

    // Move select into wrapper
    const parent = selectEl.parentNode;
    parent.insertBefore(wrap, selectEl.nextSibling);
    wrap.appendChild(selectEl);
    wrap.appendChild(btn);

    // store references
    wrap.__neoMenu = menu;

    // mark/select styling
    selectEl.dataset.neoEnhanced = '1';
    selectEl.classList.add('neo-combo-native');
    selectEl.tabIndex = -1;

    _buildOptions(selectEl, wrap);
    _syncFromSelect(selectEl, wrap);

    // events
    btn.addEventListener('click', () => _toggle(wrap));
    btn.addEventListener('keydown', (e) => {
      if (selectEl.disabled) return;
      if (e.key === 'ArrowDown' || e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        _open(wrap);
      }
      if (e.key === 'Escape') {
        e.preventDefault();
        _closeOpen();
      }
    });

    // option click (delegation)
    options.addEventListener('click', (e) => {
      const opt = e.target && e.target.closest && e.target.closest('.neo-combo-opt');
      if (!opt || opt.classList.contains('is-disabled')) return;
      const v = opt.getAttribute('data-value');
      selectEl.value = v;
      selectEl.dispatchEvent(new Event('change', { bubbles: true }));
      _syncFromSelect(selectEl, wrap);
      _closeOpen();
      btn.focus();
    });

    // option keyboard nav
    options.addEventListener('keydown', (e) => {
      const items = Array.from(menu.querySelectorAll('.neo-combo-opt')).filter(i => !i.hidden && !i.classList.contains('is-disabled'));
      if (!items.length) return;
      const cur = document.activeElement;
      const idx = items.indexOf(cur);

      if (e.key === 'Escape') {
        e.preventDefault();
        _closeOpen();
        btn.focus();
        return;
      }
      if (e.key === 'ArrowDown') {
        e.preventDefault();
        const next = items[Math.min(items.length - 1, (idx < 0 ? 0 : idx + 1))];
        next && next.focus && next.focus();
        return;
      }
      if (e.key === 'ArrowUp') {
        e.preventDefault();
        const prev = items[Math.max(0, (idx < 0 ? 0 : idx - 1))];
        prev && prev.focus && prev.focus();
        return;
      }
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        if (cur && cur.classList && cur.classList.contains('neo-combo-opt')) cur.click();
      }
    });

    // make options focusable
    function _applyOptionTabIndex() {
      menu.querySelectorAll('.neo-combo-opt').forEach((it) => {
        it.tabIndex = it.classList.contains('is-disabled') ? -1 : 0;
      });
    }
    _applyOptionTabIndex();

    // search
    const searchInp = menu.querySelector('.neo-combo-search input');
    if (searchInp) {
      searchInp.addEventListener('input', () => {
        _filterOptions(menu, searchInp.value);
      });
      searchInp.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
          e.preventDefault();
          searchInp.value = '';
          _filterOptions(menu, '');
          _closeOpen();
          btn.focus();
        }
        if (e.key === 'ArrowDown') {
          e.preventDefault();
          const first = Array.from(menu.querySelectorAll('.neo-combo-opt')).find(i => !i.hidden && !i.classList.contains('is-disabled'));
          first && first.focus && first.focus();
        }
      });
    }

    // sync on select change
    selectEl.addEventListener('change', () => _syncFromSelect(selectEl, wrap));

    // observe options changes
    const mo = new MutationObserver(() => {
      _buildOptions(selectEl, wrap);
      _syncFromSelect(selectEl, wrap);
      _applyOptionTabIndex();
      const inp = menu.querySelector('.neo-combo-search input');
      if (inp) _filterOptions(menu, inp.value);
      if (!menu.hidden) _applyMenuSizing(wrap);
    });
    mo.observe(selectEl, { childList: true, subtree: true, attributes: true });
    wrap.__neoMO = mo;

    // cleanup when wrapper removed
    const rmMO = new MutationObserver(() => {
      if (!document.body.contains(wrap)) {
        try { mo.disconnect(); } catch (_) {}
        try { rmMO.disconnect(); } catch (_) {}
        if (menu && menu.parentNode) menu.parentNode.removeChild(menu);
        if (OPEN.wrap === wrap) _closeOpen();
      }
    });
    try { rmMO.observe(document.body, { childList: true, subtree: true }); } catch (_) {}
  }

  function enhanceSelects(root = document) {
    const scope = root || document;
    const selects = scope.querySelectorAll ? scope.querySelectorAll('select.input, select.select, select[data-neo-combo="1"]') : [];
    selects.forEach(enhanceSelect);
  }

  // global close handlers
  document.addEventListener('click', (e) => {
    if (!OPEN.wrap) return;

    const inWrap = OPEN.wrap && e.target && e.target.closest && e.target.closest('.neo-combo') === OPEN.wrap;
    const inMenu = OPEN.menu && OPEN.menu.contains && OPEN.menu.contains(e.target);

    if (inWrap || inMenu) return;
    _closeOpen();
  }, { capture: true });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') _closeOpen();
  });
  document.addEventListener('neo:modal-close', () => _closeOpen());

  // auto enhance for dynamically added nodes
  const docMO = new MutationObserver((mutations) => {
    for (const m of mutations) {
      for (const node of Array.from(m.addedNodes || [])) {
        if (!node || node.nodeType !== 1) continue;
        if (node.matches && node.matches('select')) enhanceSelect(node);
        enhanceSelects(node);
      }
    }
  });
  try {
    docMO.observe(document.body, { childList: true, subtree: true });
  } catch (_) {}

  // Patch modalOpen to auto-enhance selects inside modals
  const _origModalOpen = NEO.modalOpen;
  if (typeof _origModalOpen === 'function') {
    NEO.modalOpen = function (title, bodyNode, actionNodes) {
      _origModalOpen(title, bodyNode, actionNodes);
      const modalBody = document.getElementById('uiModalBody');
      if (modalBody) enhanceSelects(modalBody);
    };
  }

  // Export
  NEO.enhanceSelect = enhanceSelect;
  NEO.enhanceSelects = enhanceSelects;

  // Initial pass
  enhanceSelects(document);
})();
