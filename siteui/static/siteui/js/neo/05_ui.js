(function () {
  const NEO = window.NEO || (window.NEO = {});
  const { el, qs } = NEO;

  // UI: sidebar toggle (desktop: collapse, mobile: off-canvas)
  // -----------------------------
  const btn = document.getElementById('toggleSidebar');
  const sidebar = document.getElementById('sidebar');
  const mobileMql = window.matchMedia && window.matchMedia('(max-width: 980px)');

  function ensureNavOverlay() {
    let overlay = document.getElementById('navOverlay');
    if (overlay) return overlay;
    overlay = document.createElement('div');
    overlay.id = 'navOverlay';
    overlay.className = 'nav-overlay';
    overlay.addEventListener('click', () => document.body.classList.remove('nav-open'));
    document.body.appendChild(overlay);
    return overlay;
  }

  function openNav() {
    ensureNavOverlay();
    document.body.classList.add('nav-open');
  }
  function closeNav() {
    document.body.classList.remove('nav-open');
  }

  if (btn && sidebar) {
    btn.addEventListener('click', () => {
      const isMobile = mobileMql && mobileMql.matches;
      if (isMobile) {
        ensureNavOverlay();
        document.body.classList.toggle('nav-open');
      } else {
        sidebar.classList.toggle('collapsed');
      }
    });

    // Close drawer on navigation click (mobile)
    sidebar.addEventListener('click', (e) => {
      const isMobile = mobileMql && mobileMql.matches;
      if (!isMobile) return;
      const link = e.target && e.target.closest && e.target.closest('a.nav-item');
      if (link) closeNav();
    });

    // Escape closes mobile nav
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && document.body.classList.contains('nav-open')) {
        closeNav();
      }
    });

    // When switching to desktop, ensure drawer is closed
    window.addEventListener('resize', () => {
      const isMobile = mobileMql && mobileMql.matches;
      if (!isMobile) closeNav();
    });

    // Prepare overlay early on mobile
    if (mobileMql && mobileMql.matches) ensureNavOverlay();
  }
  // -----------------------------
  // Toasts (lazy lookup: toast markup can be after scripts)
  // -----------------------------
  function getToastStack() {
    return document.getElementById('toastStack');
  }

  function showToast(text, kind = 'info') {
    const toastStack = getToastStack();
    if (!toastStack) {
      // Retry once in case DOM is still parsing
      if (!showToast.__retried) {
        showToast.__retried = true;
        setTimeout(() => showToast(text, kind), 0);
      }
      return;
    }
    const item = el('div', { class: `toast-item ${kind}` }, [
      el('div', { class: 'toast-text' }, String(text ?? '')),
      el('button', { class: 'toast-x', type: 'button' }, '×'),
    ]);
    qs('.toast-x', item).addEventListener('click', () => item.remove());
    toastStack.appendChild(item);
    setTimeout(() => item.remove(), 5000);
  }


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


  // Export UI helpers
  NEO.showToast = showToast;
  if (typeof revealNow === 'function') NEO.revealNow = revealNow;
})();
