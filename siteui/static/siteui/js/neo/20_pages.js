(function () {
  const NEO = window.NEO || (window.NEO = {});
  const pageRoot = document.getElementById('pageRoot');
  const { t, apiFetch, apiFetchList, apiFetchPaged, normalizeExportFormat, buildReportExportUrls, downloadFile, el, fmtDate, fmtTime, qs, modalOpen, modalClose, drawBarChart, drawLineChart, drawDonutChart, drawHeatmapChart, showToast, refreshNotifBadge, revealNow } = NEO;

  function clearInputError(inputEl) {
    if (!inputEl) return;
    inputEl.classList.remove('is-invalid');
    inputEl.removeAttribute('aria-invalid');
    const next = inputEl.nextElementSibling;
    if (next && next.classList && next.classList.contains('field-error')) next.remove();
  }

  function setInputError(inputEl, message) {
    if (!inputEl) return;
    inputEl.classList.add('is-invalid');
    inputEl.setAttribute('aria-invalid', 'true');
    const msg = String(message || '').trim();
    if (!msg) return;
    let node = inputEl.nextElementSibling;
    if (!(node && node.classList && node.classList.contains('field-error'))) {
      node = el('div', { class: 'field-error' }, msg);
      inputEl.insertAdjacentElement('afterend', node);
    } else {
      node.textContent = msg;
    }
  }

  function clearManyInputErrors(items) {
    (items || []).forEach((x) => clearInputError(x));
  }

  function isValidEmailLike(value) {
    const s = String(value || '').trim();
    if (!s) return true;
    return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(s);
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
      // Workspaces endpoint may be paginated. Always unwrap to a plain list.
      const workspaces = await apiFetchList('/api/workspaces/');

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

      const RU2LAT = {
        'а':'a','б':'b','в':'v','г':'g','д':'d','е':'e','ё':'yo','ж':'zh','з':'z','и':'i','й':'y','к':'k','л':'l','м':'m','н':'n','о':'o','п':'p','р':'r','с':'s','т':'t','у':'u','ф':'f','х':'h','ц':'ts','ч':'ch','ш':'sh','щ':'sch','ъ':'','ы':'y','ь':'','э':'e','ю':'yu','я':'ya'
      };
      function _translitRu(s) {
        return String(s || '').split('').map((ch) => {
          const low = ch.toLowerCase();
          if (RU2LAT.hasOwnProperty(low)) return RU2LAT[low];
          return ch;
        }).join('');
      }
      function slugify(x) {
        const s = _translitRu(String(x || ''));
        return s.toLowerCase().trim()
          .replace(/[^a-z0-9\s-]/g, '')
          .replace(/\s+/g, '-')
          .replace(/-+/g, '-')
          .replace(/^-|-$/g, '')
          || ('ws-' + Math.random().toString(36).slice(2, 10));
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
        clearManyInputErrors([wsSel, wsName, wsSlug, keyInput, nameInput, descInput]);

        try {
          let workspace_id = wsSel.value;
          if (!workspace_id) {
            setInputError(wsSel, 'обязательное поле');
            throw new Error('выберите воркспейс');
          }
          if (workspace_id === '__new__') {
            const wsTitle = (wsName.value || '').trim();
            if (!wsTitle) {
              setInputError(wsName, 'обязательное поле');
              throw new Error('введите название воркспейса');
            }
            if (wsTitle.length < 2 || wsTitle.length > 200) {
              setInputError(wsName, 'длина: 2-200 символов');
              throw new Error('название воркспейса: 2-200 символов');
            }
            let slug = (wsSlug.value || '').trim().toLowerCase();
            slug = slug || slugify(wsTitle);
            if (!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(slug)) {
              setInputError(wsSlug, 'только a-z, 0-9 и "-"');
              throw new Error('slug воркспейса: только a-z, 0-9 и "-"');
            }
            if (slug.length < 2 || slug.length > 200) {
              setInputError(wsSlug, 'длина: 2-200 символов');
              throw new Error('slug воркспейса: 2-200 символов');
            }
            let finalSlug = slug;
            try {
              const ws = await apiFetch('/api/workspaces/', { method: 'POST', body: JSON.stringify({ name: wsTitle, slug: finalSlug }) });
              workspace_id = String(ws.id);
            } catch (e) {
              const sErr = (e && e.data && e.data.slug) ? String(Array.isArray(e.data.slug) ? e.data.slug[0] : e.data.slug) : '';
              const looksDup = /already exists|exists|уже существует|занят/i.test(sErr);
              if (looksDup) {
                finalSlug = `${finalSlug}-${Math.random().toString(36).slice(2, 6)}`;
                const ws2 = await apiFetch('/api/workspaces/', { method: 'POST', body: JSON.stringify({ name: wsTitle, slug: finalSlug }) });
                workspace_id = String(ws2.id);
              } else {
                throw e;
              }
            }
          }

          const key = (keyInput.value || '').trim().toUpperCase();
          const name = (nameInput.value || '').trim();
          const description = (descInput.value || '').trim();
          if (!key) {
            setInputError(keyInput, 'обязательное поле');
            throw new Error('ключ обязателен');
          }
          if (!/^[A-Z0-9][A-Z0-9_-]{1,15}$/.test(key)) {
            setInputError(keyInput, 'формат: 2-16 символов A-Z 0-9 _ -');
            throw new Error('ключ проекта: 2-16 символов A-Z 0-9 _ -');
          }
          if (!name) {
            setInputError(nameInput, 'обязательное поле');
            throw new Error('название обязательно');
          }
          if (name.length < 2 || name.length > 200) {
            setInputError(nameInput, 'длина: 2-200 символов');
            throw new Error('название проекта: 2-200 символов');
          }
          if (description.length > 4000) {
            setInputError(descInput, 'максимум 4000 символов');
            throw new Error('описание слишком длинное');
          }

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
    const u = qs('#pfUsername');
    const e = qs('#pfEmail');
    const f = qs('#pfFirst');
    const l = qs('#pfLast');
    const a = qs('#pfAvatar');
    const af = qs('#pfAvatarFile');
    const afBtn = qs('#pfAvatarUploadBtn');
    const previewAvatar = qs('#pfAvatarPreview');
    const previewName = qs('#pfPreviewName');
    const previewMail = qs('#pfPreviewMail');
    const sidebarAvatar = document.getElementById('sidebarUserAvatar');
    const sidebarName = document.getElementById('sidebarUserName');
    const sidebarMail = document.getElementById('sidebarUserEmail');

    function normalizeAvatarUrl(value) {
      const raw = String(value || '').trim();
      if (!raw) return '';
      try {
        const parsed = new URL(raw, window.location.origin);
        const protocol = String(parsed.protocol || '').toLowerCase();
        if (protocol !== 'http:' && protocol !== 'https:') return '';
        return parsed.href;
      } catch (_) {
        return '';
      }
    }

    function buildDisplayName(firstName, lastName, username) {
      const full = `${String(firstName || '').trim()} ${String(lastName || '').trim()}`.trim();
      return full || String(username || '').trim() || 'Пользователь';
    }

    function avatarInitial(name) {
      const text = String(name || '').trim();
      if (!text) return 'U';
      return text.slice(0, 1).toUpperCase();
    }

    function renderAvatarNode(node, name, avatarUrl) {
      if (!node) return;
      const safeUrl = normalizeAvatarUrl(avatarUrl);
      node.innerHTML = '';
      if (safeUrl) {
        node.appendChild(el('img', { src: safeUrl, alt: name || 'avatar', loading: 'lazy' }));
      } else {
        node.textContent = avatarInitial(name);
      }
    }

    function syncProfilePreview() {
      const displayName = buildDisplayName(f?.value, l?.value, u?.value);
      if (previewName) previewName.textContent = displayName;
      if (previewMail) previewMail.textContent = (e?.value || '').trim() || '—';
      renderAvatarNode(previewAvatar, displayName, a?.value);
    }

    function syncSidebar(userData) {
      const displayName = buildDisplayName(userData?.first_name, userData?.last_name, userData?.username);
      if (sidebarName) sidebarName.textContent = userData?.username || displayName;
      if (sidebarMail) sidebarMail.textContent = userData?.email || '';
      renderAvatarNode(sidebarAvatar, displayName, userData?.avatar_url || '');
      window.__USER_AVATAR_URL = userData?.avatar_url || '';
    }

    if (f) f.addEventListener('input', syncProfilePreview);
    if (l) l.addEventListener('input', syncProfilePreview);
    if (a) a.addEventListener('input', () => {
      clearInputError(a);
      syncProfilePreview();
    });

    try {
      const me = await apiFetch('/api/auth/me/');
      if (u) u.value = me.username || '';
      if (e) e.value = me.email || '';
      if (f) f.value = me.first_name || '';
      if (l) l.value = me.last_name || '';
      if (a) a.value = me.avatar_url || '';
      syncProfilePreview();
      syncSidebar(me);
    } catch (err) {
      showToast(err.message, 'error');
    }

    if (afBtn && af) {
      afBtn.onclick = async () => {
        const file = af.files && af.files[0] ? af.files[0] : null;
        if (!file) {
          showToast('выбери файл аватара', 'error');
          return;
        }
        if (!String(file.type || '').toLowerCase().startsWith('image/')) {
          showToast('аватар должен быть изображением', 'error');
          return;
        }
        if (Number(file.size || 0) > 5 * 1024 * 1024) {
          showToast('максимальный размер аватара 5MB', 'error');
          return;
        }
        const fd = new FormData();
        fd.append('avatar', file);
        afBtn.disabled = true;
        try {
          const saved = await apiFetch('/api/auth/me/avatar/', { method: 'POST', body: fd });
          if (a) {
            a.value = saved.avatar_url || '';
            clearInputError(a);
          }
          if (af) af.value = '';
          syncProfilePreview();
          syncSidebar(saved);
          showToast('аватар обновлён');
        } catch (err) {
          showToast(err.message || 'не удалось загрузить аватар', 'error');
        } finally {
          afBtn.disabled = false;
        }
      };
    }

    form.onsubmit = async (e) => {
      e.preventDefault();
      if (a) clearInputError(a);
      const avatarRaw = (a?.value || '').trim();
      if (avatarRaw && !normalizeAvatarUrl(avatarRaw)) {
        if (a) setInputError(a, 'разрешены только ссылки http/https');
        showToast('некорректный url аватара', 'error');
        return;
      }
      const payload = {
        first_name: (f?.value || '').trim(),
        last_name: (l?.value || '').trim(),
        avatar_url: avatarRaw,
      };
      try {
        const saved = await apiFetch('/api/auth/me/', { method: 'PATCH', body: JSON.stringify(payload) });
        if (a) a.value = saved.avatar_url || '';
        syncProfilePreview();
        syncSidebar(saved);
        showToast('профиль сохранён');
      } catch (err) {
        const avatarErrors = err?.data?.avatar_url;
        if (a && avatarErrors && avatarErrors.length) {
          setInputError(a, String(avatarErrors[0]));
        }
        showToast(err.message, 'error');
      }
    };
  }

  async function loadAdminPanel() {
    const flags = window.__UI_FLAGS || {};
    const canMembersManage = !!flags.workspace_members_manage;
    const canInvitesManage = !!flags.workspace_invites_manage;
    const canPermsManage = !!flags.workspace_permissions_manage;

    const wsSel = document.getElementById('adWorkspace');
    const membersList = document.getElementById('adMembers');
    const invitesList = document.getElementById('adInvites');
    const inviteForm = document.getElementById('adInviteForm');
    const inviteRoleSel = document.getElementById('adInviteRole');
    const auditList = document.getElementById('adAudit');
    const auditPrev = document.getElementById('adAuditPrev');
    const auditNext = document.getElementById('adAuditNext');
    const auditInfo = document.getElementById('adAuditPageInfo');
    const auditSizeSel = document.getElementById('adAuditPageSize');
    const permsTable = document.getElementById('adPermsTable');
    const permsSearch = document.getElementById('adPermsSearch');
    const permsCount = document.getElementById('adPermsCount');
    const permsHint = document.getElementById('adPermsHint');
    const hint = document.getElementById('adHint');
    const reloadBtn = document.getElementById('adReload');
    if (!wsSel) return;

    let roles = [];
    let auditPage = 1;
    let auditPageSize = auditSizeSel ? (parseInt(auditSizeSel.value, 10) || 25) : 25;
    const permsAccessByWs = new Map();
    const permsDataCache = new Map();

    function wsKey(wsId) {
      return String(wsId || '');
    }

    async function probePermissionsAccess(wsId) {
      const key = wsKey(wsId);
      if (permsAccessByWs.has(key)) return permsAccessByWs.get(key);
      try {
        const data = await apiFetch(`/api/workspaces/${wsId}/permissions/`);
        permsAccessByWs.set(key, true);
        permsDataCache.set(key, data);
        return true;
      } catch (e) {
        if (e && e.status === 403) {
          permsAccessByWs.set(key, false);
          return false;
        }
        throw e;
      }
    }

    async function fillRoles() {
      // Roles endpoint may be paginated. Always unwrap to a plain list.
      roles = await apiFetchList('/api/workspaces/roles/');
      if (inviteRoleSel) {
        inviteRoleSel.innerHTML = '';
        (roles || []).forEach(r => inviteRoleSel.appendChild(el('option', { value: r.id }, r.name)));
      }
    }

    async function fillWorkspaces() {
      // Workspaces endpoint may be paginated. Always unwrap to a plain list.
      const wss = await apiFetchList('/api/workspaces/');
      const prevValue = wsSel.value;
      wsSel.innerHTML = '';
      if (!wss || !wss.length) {
        wsSel.innerHTML = '<option value="">нет воркспейсов</option>';
        return;
      }

      if (canPermsManage && permsTable) {
        for (const w of (wss || [])) {
          try {
            await probePermissionsAccess(w.id);
          } catch (_) {
            // keep workspace visible even if probe failed by network/server
          }
        }
      }

      (wss || []).forEach(w => {
        const canManage = canPermsManage ? (permsAccessByWs.get(wsKey(w.id)) === true) : true;
        const label = canManage ? `${w.name}` : `${w.name} · readonly`;
        wsSel.appendChild(el('option', { value: w.id }, label));
      });

      const manageable = canPermsManage
        ? (wss || []).find(w => permsAccessByWs.get(wsKey(w.id)) === true)
        : null;
      const keepPrev = (wss || []).find(w => String(w.id) === String(prevValue));
      wsSel.value = keepPrev ? String(prevValue) : String((manageable && manageable.id) || (wss[0] && wss[0].id) || '');
    }

    function roleName(id) {
      const r = (roles || []).find(x => String(x.id) === String(id));
      return r ? r.name : `role #${id}`;
    }

    function applyPermissionsFilter() {
      if (!permsTable) return;
      const tbody = permsTable.querySelector('tbody');
      if (!tbody) return;
      const q = String((permsSearch && permsSearch.value) || '').trim().toLowerCase();
      const permRows = Array.from(tbody.querySelectorAll('tr.matrix-row'));
      const groupRows = Array.from(tbody.querySelectorAll('tr.matrix-group-row'));
      let visible = 0;
      const total = permRows.length;

      permRows.forEach((row) => {
        const hay = String(row.getAttribute('data-search') || '').toLowerCase();
        const ok = !q || hay.includes(q);
        row.hidden = !ok;
        if (ok) visible += 1;
      });

      groupRows.forEach((g) => {
        const groupKey = String(g.getAttribute('data-group-key') || '');
        const hasVisible = permRows.some((r) => !r.hidden && String(r.getAttribute('data-group-key') || '') === groupKey);
        g.hidden = !hasVisible;
      });

      const oldEmpty = tbody.querySelector('tr.matrix-empty-search');
      if (oldEmpty) oldEmpty.remove();
      if (q && total > 0 && visible === 0) {
        const colSpan = Math.max(2, permsTable.querySelectorAll('thead th').length || 2);
        tbody.appendChild(el('tr', { class: 'matrix-empty-search' }, [
          el('td', { colSpan }, 'ничего не найдено по фильтру'),
        ]));
      }

      if (permsCount) {
        permsCount.textContent = q ? `${visible}/${total}` : String(total);
      }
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
        const msg = (e && e.status === 403)
          ? 'Нет доступа к управлению участниками для этого workspace.'
          : (e.message || 'не удалось загрузить участников');
        membersList.appendChild(el('div', { class: 'muted' }, msg));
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
        const msg = (e && e.status === 403)
          ? 'Нет доступа к инвайтам для этого workspace.'
          : (e.message || 'не удалось загрузить инвайты');
        invitesList.appendChild(el('div', { class: 'muted' }, msg));
      }
    }

    async function renderPermissions(wsId) {
      if (!permsTable) return;
      const thead = permsTable.querySelector('thead');
      const tbody = permsTable.querySelector('tbody');
      if (!thead || !tbody) return;
      const key = wsKey(wsId);
      permsTable.classList.remove('is-forbidden');

      function renderState(message, type = 'muted') {
        thead.innerHTML = '';
        thead.appendChild(el('tr', {}, [el('th', {}, 'действие'), el('th', { class: 'mono' }, 'роли')]));
        tbody.innerHTML = '';
        tbody.appendChild(el('tr', { class: `matrix-state-row state-${type}` }, [
          el('td', { class: `matrix-state ${type}`, colSpan: 2 }, message),
        ]));
        if (permsCount) permsCount.textContent = '—';
      }

      try {
        renderState('загрузка...');
        let data = permsDataCache.get(key);
        if (!data) {
          data = await apiFetch(`/api/workspaces/${wsId}/permissions/`);
          permsDataCache.set(key, data);
        }
        permsAccessByWs.set(key, true);
        const rolesList = data.roles || [];
        const permRows = data.permissions || [];

        thead.innerHTML = '';
        thead.appendChild(el('tr', {}, [
          el('th', {}, 'действие'),
          ...rolesList.map((r) => el('th', { class: 'mono' }, [
            el('div', { class: 'matrix-role-head' }, r.name || r.code || `role #${r.id}`),
            el('div', { class: 'matrix-role-code mono' }, r.code || `id:${r.id}`),
          ])),
        ]));

        tbody.innerHTML = '';
        const grouped = new Map();
        (permRows || []).forEach((p) => {
          const g = String(p.group || 'Прочее');
          if (!grouped.has(g)) grouped.set(g, []);
          grouped.get(g).push(p);
        });
        const groups = Array.from(grouped.keys()).sort((a, b) => a.localeCompare(b));

        let rowIndex = 0;
        groups.forEach((groupName) => {
          const groupKey = String(groupName).toLowerCase().replace(/[^a-z0-9а-яё]+/gi, '-');
          tbody.appendChild(el('tr', { class: 'matrix-group-row', 'data-group-key': groupKey }, [
            el('td', { colSpan: Math.max(2, rolesList.length + 1) }, groupName),
          ]));

          (grouped.get(groupName) || []).forEach((p) => {
            const cells = [];
            const left = el('td', { class: 'matrix-action' }, [
              el('div', { class: 'matrix-action-title' }, p.label || p.code),
              el('div', { class: 'muted mono matrix-action-code' }, p.code || '—'),
            ]);
            cells.push(left);

            (p.roles || []).forEach((r) => {
              const cb = el('input', { type: 'checkbox', checked: !!r.is_enabled, 'aria-label': `${p.code || p.label || 'perm'} / ${r.role_id}` });
              cb.title = r.is_overridden ? 'кастомное значение' : 'значение по умолчанию';
              cb.onchange = async () => {
                const next = !!cb.checked;
                cb.disabled = true;
                try {
                  await apiFetch(`/api/workspaces/${wsId}/permissions/`, {
                    method: 'PATCH',
                    body: JSON.stringify({ role_id: Number(r.role_id), code: p.code, is_enabled: next }),
                  });
                  permsDataCache.delete(key);
                  showToast('право обновлено');
                  await renderPermissions(wsId);
                } catch (e) {
                  cb.checked = !next;
                  showToast(e.message, 'error');
                } finally {
                  cb.disabled = false;
                }
              };
              const note = el('div', { class: `matrix-cell-note${r.is_overridden ? ' is-overridden' : ''}` }, r.is_overridden ? 'custom' : 'default');
              const toggle = el('label', { class: 'matrix-switch', title: cb.title }, [
                cb,
                el('span', { class: 'matrix-switch-track' }, [
                  el('span', { class: 'matrix-switch-thumb' }),
                ]),
              ]);
              cells.push(el('td', { class: 'mono matrix-toggle' }, [
                el('div', { class: 'matrix-cell-stack' }, [toggle, note]),
              ]));
            });

            const trNode = el('tr', {
              class: 'matrix-row',
              'data-group-key': groupKey,
              'data-search': `${p.label || ''} ${p.code || ''} ${groupName || ''}`,
            }, cells);
            trNode.style.setProperty('--row-index', String(rowIndex));
            rowIndex += 1;
            tbody.appendChild(trNode);
          });
        });

        if (!permRows.length) {
          tbody.appendChild(el('tr', {}, el('td', { class: 'muted', colSpan: Math.max(2, rolesList.length + 1) }, 'нет данных')));
        }
        applyPermissionsFilter();
        if (typeof revealNow === 'function') revealNow('#adPermsTable tbody tr.matrix-row');
        if (permsHint) permsHint.textContent = 'Изменения применяются сразу и сохраняются как отклонения от прав роли по умолчанию.';
      } catch (e) {
        if (e && e.status === 403) {
          permsAccessByWs.set(key, false);
          permsDataCache.delete(key);
          permsTable.classList.add('is-forbidden');
          renderState('Нет доступа к матрице прав для этого workspace. Нужно право workspace.roles.permissions.manage.', 'forbidden');
          if (permsHint) permsHint.textContent = 'Для матрицы прав нужно действие workspace.roles.permissions.manage.';
          return;
        }
        renderState(e.message || 'ошибка загрузки матрицы', 'muted');
        if (permsHint) permsHint.textContent = 'Не удалось загрузить матрицу прав.';
      }
    }

    async function renderAudit(wsId) {
      if (!auditList) return;
      try {
        auditList.innerHTML = '<div class="muted">загрузка...</div>';
        const { items: a, count } = await apiFetchPaged(`/api/audit/?workspace_id=${wsId}`, { page: auditPage, page_size: auditPageSize });
        auditList.innerHTML = '';
        (a || []).forEach(x => auditList.appendChild(el('div', { class: 'list-item' }, [
          el('div', { class: 'pill' }, fmtTime(x.created_at)),
          el('div', { class: 'list-text' }, `${x.entity_type}:${x.action}`),
        ])));
        if (!a || !a.length) auditList.appendChild(el('div', { class: 'muted' }, 'нет событий'));

        const totalPages = auditPageSize ? Math.max(1, Math.ceil((count || 0) / auditPageSize)) : 1;
        if (auditInfo) auditInfo.textContent = `страница ${auditPage} / ${totalPages} · всего ${count ?? 0}`;
        if (auditPrev) auditPrev.disabled = auditPage <= 1;
        if (auditNext) auditNext.disabled = auditPage >= totalPages;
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
      if (hint) {
        if (canPermsManage && permsTable) {
          hint.textContent = permsAccessByWs.get(wsKey(wsId)) === true
            ? 'доступ: owner/admin воркспейса'
            : 'часть действий недоступна: для матрицы прав нужна роль owner/admin';
        } else {
          hint.textContent = 'доступ к функциям панели определяется матрицей прав.';
        }
      }
      const jobs = [renderAudit(wsId)];
      if (canMembersManage && membersList) jobs.push(renderMembers(wsId));
      if (canInvitesManage && invitesList) jobs.push(renderInvites(wsId));
      if (canPermsManage && permsTable) jobs.push(renderPermissions(wsId));
      await Promise.all(jobs);
    }

    await fillRoles();
    await fillWorkspaces();
    await renderAll();

    if (reloadBtn) reloadBtn.onclick = renderAll;
    if (permsSearch) {
      permsSearch.oninput = applyPermissionsFilter;
      permsSearch.onkeydown = (e) => {
        if (e.key === 'Escape') {
          permsSearch.value = '';
          applyPermissionsFilter();
        }
      };
    }

    wsSel.onchange = async () => {
      auditPage = 1;
      await renderAll();
    };

    if (auditSizeSel) auditSizeSel.onchange = async () => {
      auditPageSize = parseInt(auditSizeSel.value, 10) || 25;
      auditPage = 1;
      await renderAudit(wsSel.value);
    };
    if (auditPrev) auditPrev.onclick = async () => {
      if (auditPage <= 1) return;
      auditPage -= 1;
      await renderAudit(wsSel.value);
    };
    if (auditNext) auditNext.onclick = async () => {
      auditPage += 1;
      await renderAudit(wsSel.value);
    };
    if (inviteForm) {
      inviteForm.onsubmit = async (e) => {
        e.preventDefault();
        const wsId = wsSel.value;
        const fd = new FormData(inviteForm);
        const emailRaw = (fd.get('email') || '').toString().trim();
        const roleRaw = String(fd.get('role_id') || '').trim();
        const emailInput = inviteForm.querySelector('input[name="email"]');
        const roleInput = inviteForm.querySelector('select[name="role_id"]');
        clearManyInputErrors([emailInput, roleInput]);
        if (!wsId) {
          showToast('выберите workspace', 'error');
          return;
        }
        if (emailRaw && !isValidEmailLike(emailRaw)) {
          setInputError(emailInput, 'некорректная почта');
          showToast('проверь формат email', 'error');
          return;
        }
        const roleIdNum = Number(roleRaw);
        if (!roleRaw || !Number.isInteger(roleIdNum) || roleIdNum <= 0) {
          setInputError(roleInput, 'выберите роль');
          showToast('роль обязательна', 'error');
          return;
        }
        const payload = {
          email: emailRaw || null,
          role_id: roleIdNum,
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
if (exportCsv) exportCsv.onclick = () => downloadFile(buildReportExportUrls({ project_id: pid, days: 365, format: 'csv' }), 'report.csv')
  .catch(e => showToast(e.message || 'не удалось скачать', 'error'));
if (exportXlsx) exportXlsx.onclick = () => downloadFile(buildReportExportUrls({ project_id: pid, days: 365, format: 'xlsx' }), 'report.xlsx')
  .catch(e => showToast(e.message || 'не удалось скачать', 'error'));
if (exportDocx) exportDocx.onclick = () => downloadFile(buildReportExportUrls({ project_id: pid, days: 365, format: 'docx' }), 'report.docx')
  .catch(e => showToast(e.message || 'не удалось скачать', 'error'));
    } catch (e) { showToast(`project: ${e.message}`, 'error'); }
  }

  async function loadNotificationsPage() {
    const list = document.getElementById('notifList');
    if (!list) return;

    const btnPrev = document.getElementById('notifPrev');
    const btnNext = document.getElementById('notifNext');
    const info = document.getElementById('notifPageInfo');
    const sizeSel = document.getElementById('notifPageSize');

    const urlParams = new URLSearchParams(window.location.search);
    let page = Math.max(1, parseInt(urlParams.get('page') || '1', 10) || 1);
    let pageSize = Math.max(1, parseInt(urlParams.get('page_size') || (sizeSel ? sizeSel.value : '25'), 10) || 25);
    if (sizeSel) sizeSel.value = String(pageSize);

    async function render() {
      try {
        list.innerHTML = '<div class="muted">загрузка...</div>';

        const { items, count } = await apiFetchPaged('/api/notifications/', { page, page_size: pageSize });

        list.innerHTML = '';
        (items || []).forEach(n => {
          const text = (n.payload && (n.payload.title || n.payload.text))
            ? (n.payload.title || n.payload.text)
            : (n.type_name || n.type_code || `type #${n.type_id}`);
          list.appendChild(el('div', { class: 'list-item' }, [
            el('div', { class: 'pill' }, n.is_read ? 'прочитано' : 'новое'),
            el('div', { class: 'list-text' }, text),
            el('div', { class: 'muted mono' }, fmtTime(n.created_at)),
          ]));
        });
        if (!items || !items.length) list.appendChild(el('div', { class: 'muted' }, 'нет уведомлений'));

        const totalPages = pageSize ? Math.max(1, Math.ceil((count || 0) / pageSize)) : 1;
        if (info) info.textContent = `страница ${page} / ${totalPages} · всего ${count ?? 0}`;
        if (btnPrev) btnPrev.disabled = page <= 1;
        if (btnNext) btnNext.disabled = page >= totalPages;

        const up = new URLSearchParams(urlParams);
        up.set('page', String(page));
        up.set('page_size', String(pageSize));
        window.history.replaceState({}, '', `${window.location.pathname}?${up.toString()}`);

        const btnAll = document.getElementById('markAllRead');
        if (btnAll) btnAll.onclick = async () => {
          await apiFetch('/api/notifications/mark-read/', { method: 'PATCH', body: JSON.stringify({}) });
          refreshNotifBadge();
          page = 1;
          await render();
        };
      } catch (e) {
        showToast(e.message, 'error');
      }
    }

    if (btnPrev) btnPrev.onclick = async () => { if (page > 1) { page -= 1; await render(); } };
    if (btnNext) btnNext.onclick = async () => { page += 1; await render(); };
    if (sizeSel) sizeSel.onchange = async () => { pageSize = parseInt(sizeSel.value, 10) || 25; page = 1; await render(); };

    await render();
  }

  async function loadTasksList() {
    const tbody = document.querySelector('table.table tbody');
    const projectSel = document.getElementById('fltProject');
    const statusSel = document.getElementById('fltStatus');
    const btnPrev = document.getElementById('tasksPrev');
    const btnNext = document.getElementById('tasksNext');
    const info = document.getElementById('tasksPageInfo');
    const sizeSel = document.getElementById('tasksPageSize');
    if (!tbody || !projectSel || !statusSel) return;

    const urlParams = new URLSearchParams(window.location.search);
    let page = Math.max(1, parseInt(urlParams.get('page') || '1', 10) || 1);
    let pageSize = Math.max(1, parseInt(urlParams.get('page_size') || (sizeSel ? sizeSel.value : '25'), 10) || 25);
    if (sizeSel) sizeSel.value = String(pageSize);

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
      tbody.innerHTML = '<tr><td colspan="6" class="muted">загрузка...</td></tr>';
      const { items: tasks, count } = await apiFetchPaged(`/api/tasks/?${query.toString()}`, { page, page_size: pageSize });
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

      const totalPages = pageSize ? Math.max(1, Math.ceil((count || 0) / pageSize)) : 1;
      if (info) info.textContent = `страница ${page} / ${totalPages} · всего ${count ?? 0}`;
      if (btnPrev) btnPrev.disabled = page <= 1;
      if (btnNext) btnNext.disabled = page >= totalPages;

      const up = new URLSearchParams(query);
      up.set('page', String(page));
      up.set('page_size', String(pageSize));
      window.history.replaceState({}, '', `${window.location.pathname}?${up.toString()}`);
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
      page = 1;
      const q = buildQueryFromUI();
      await fillStatuses(projectSel.value);
      await loadRows(q);
    };

    if (btnPrev) btnPrev.onclick = async () => {
      if (page <= 1) return;
      page -= 1;
      await loadRows(buildQueryFromUI());
    };
    if (btnNext) btnNext.onclick = async () => {
      page += 1;
      await loadRows(buildQueryFromUI());
    };
    if (sizeSel) sizeSel.onchange = async () => {
      pageSize = parseInt(sizeSel.value, 10) || 25;
      page = 1;
      await loadRows(buildQueryFromUI());
    };

    // initial render: take filters from URL (if present)
    const initialQuery = new URLSearchParams(window.location.search);
    initialQuery.delete('page');
    initialQuery.delete('page_size');
    await loadRows(initialQuery);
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
      // Settings should show all columns (including hidden)
      statuses = await apiFetch(`/api/tasks/statuses/?project_id=${pid}&include_inactive=1`);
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

        const active = el('label', { class: 'check muted', style: 'gap:8px' }, [
          el('input', { type: 'checkbox', checked: s.is_active !== false }),
          el('span', {}, 'показывать')
        ]);
        const activeInput = qs('input', active);
        activeInput.addEventListener('change', () => {
          s.is_active = activeInput.checked;
          row.style.opacity = s.is_active ? '1' : '0.6';
        });

        const done = el('label', { class: 'check muted', style: 'gap:8px' }, [
          el('input', { type: 'checkbox', checked: !!s.is_done }),
          el('span', {}, 'готово')
        ]);
        qs('input', done).addEventListener('change', () => { s.is_done = qs('input', done).checked; });

        const up = el('button', { class: 'icon-btn', type: 'button', title: 'вверх' }, '↑');
        up.onclick = () => { if (idx <= 0) return; swap(idx, idx - 1); renderList(); };

        const down = el('button', { class: 'icon-btn', type: 'button', title: 'вниз' }, '↓');
        down.onclick = () => { if (idx >= state.order.length - 1) return; swap(idx, idx + 1); renderList(); };

        const toggleVis = el('button', { class: 'icon-btn', type: 'button', title: 'скрыть/вернуть' }, '');
        const syncToggleVisLabel = () => { toggleVis.textContent = (s.is_active === false ? '↺' : '◑'); };
        syncToggleVisLabel();
        toggleVis.onclick = () => {
          s.is_active = (s.is_active === false);
          activeInput.checked = s.is_active !== false;
          row.style.opacity = s.is_active ? '1' : '0.6';
          syncToggleVisLabel();
        };

        row.appendChild(drag);
        row.appendChild(name);
        row.style.opacity = s.is_active !== false ? '1' : '0.6';
        row.appendChild(active);
        row.appendChild(done);
        row.appendChild(up);
        row.appendChild(down);
        row.appendChild(toggleVis);
        list.appendChild(row);
      });

      if (!state.order.length) list.appendChild(el('div', { class: 'muted' }, 'колонок нет'));
    }

    addBtn.onclick = async () => {
      const nm = (addName.value || '').trim();
      clearInputError(addName);
      if (!nm) {
        setInputError(addName, 'обязательное поле');
        return showToast('введите название колонки', 'error');
      }
      if (nm.length < 2 || nm.length > 100) {
        setInputError(addName, 'длина: 2-100 символов');
        return showToast('название колонки: 2-100 символов', 'error');
      }
      const exists = state.order.some((sid) => {
        const cur = state.byId.get(sid);
        return cur && String(cur.name || '').trim().toLowerCase() === nm.toLowerCase();
      });
      if (exists) {
        setInputError(addName, 'такая колонка уже есть');
        return showToast('колонка с таким названием уже существует', 'error');
      }
      try {
        const created = await apiFetch('/api/tasks/statuses/', {
          method: 'POST',
          body: JSON.stringify({ project_id: Number(pid), name: nm, is_done: qs('input', addDone).checked, is_active: true })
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
        const staleIds = new Set();
        let existingIds = null;
        try {
          const current = await apiFetch(`/api/tasks/statuses/?project_id=${pid}&include_inactive=1`);
          existingIds = new Set((current || []).map(x => Number(x.id)));
        } catch (_) {
          existingIds = null;
        }

        for (const id of state.order) {
          if (existingIds && !existingIds.has(Number(id))) {
            staleIds.add(Number(id));
            continue;
          }
          const s = state.byId.get(id);
          if (!s) continue;
          const nm = (s.name || '').trim();
          if (!nm || nm.length < 2 || nm.length > 100) {
            showToast('название колонки: 2-100 символов', 'error');
            return;
          }
          const duplicate = state.order.some((otherId) => {
            if (otherId === id) return false;
            const other = state.byId.get(otherId);
            return other && String(other.name || '').trim().toLowerCase() === nm.toLowerCase();
          });
          if (duplicate) {
            showToast(`дубликат названия колонки: ${nm}`, 'error');
            return;
          }
          try {
            await apiFetch(`/api/tasks/statuses/${id}/`, {
              method: 'PATCH',
              body: JSON.stringify({ name: nm, is_done: !!s.is_done, is_active: s.is_active !== false })
            });
          } catch (err) {
            if (err && err.status === 404) {
              staleIds.add(Number(id));
              continue;
            }
            throw err;
          }
        }

        if (staleIds.size) {
          state.order = state.order.filter(id => !staleIds.has(Number(id)));
          state.initialOrder = state.initialOrder.filter(id => !staleIds.has(Number(id)));
          Array.from(staleIds).forEach(id => state.byId.delete(id));
        }

        const reorderIds = existingIds
          ? state.order.filter(id => existingIds.has(Number(id)))
          : state.order.slice();
        const same = state.initialOrder.length === reorderIds.length && state.initialOrder.every((v, i) => v === reorderIds[i]);
        if (!same && reorderIds.length) {
          await apiFetch('/api/tasks/statuses/reorder/', { method: 'POST', body: JSON.stringify({ project_id: Number(pid), ids: reorderIds }) });
        }

        if (staleIds.size) {
          showToast('часть колонок была обновлена извне и пропущена');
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
    const canMoveTasks = !!(window.__UI_FLAGS && window.__UI_FLAGS.task_move);

    async function persistZoneOrder(zone, projectId) {
      if (!zone) return;
      const statusId = Number(zone.getAttribute('data-status-id') || 0);
      if (!statusId || !projectId) return;
      const ids = Array.from(zone.querySelectorAll('[data-card]'))
        .map((n) => Number(n.getAttribute('data-task-id') || 0))
        .filter((id) => Number.isFinite(id) && id > 0);
      if (!ids.length) return;
      await apiFetch('/api/tasks/reorder/', {
        method: 'POST',
        body: JSON.stringify({
          project_id: Number(projectId),
          status_id: statusId,
          task_ids: ids,
        }),
      });
    }

    function syncCounts() {
      const cols = board.querySelectorAll('.kanban-col');
      cols.forEach((col) => {
        const zone = col.querySelector('[data-dropzone]');
        const countNode = col.querySelector('.kanban-count');
        if (!zone || !countNode) return;
        countNode.textContent = String(zone.querySelectorAll('[data-card]').length);
      });
    }

    function getDragAfterElement(zone, y, draggedCard) {
      const cards = Array.from(zone.querySelectorAll('[data-card]')).filter((n) => n !== draggedCard);
      let closest = { offset: Number.NEGATIVE_INFINITY, element: null };
      cards.forEach((child) => {
        const box = child.getBoundingClientRect();
        const offset = y - box.top - box.height / 2;
        if (offset < 0 && offset > closest.offset) {
          closest = { offset, element: child };
        }
      });
      return closest.element;
    }

    function sortByStoredOrder(tasksList) {
      return tasksList.slice().sort((a, b) => {
        const oa = Number(a.kanban_order || 0);
        const ob = Number(b.kanban_order || 0);
        if (oa !== ob) return oa - ob;
        return Number(a.id || 0) - Number(b.id || 0);
      });
    }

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
      let originZone = null;
      let originNext = null;

      cards.forEach(card => {
        card.addEventListener('dragstart', (e) => {
          if (!canMoveTasks) {
            e.preventDefault();
            return;
          }
          dragged = card;
          originZone = card.parentElement;
          originNext = card.nextElementSibling;
          card.style.opacity = '0.6';
          e.dataTransfer.effectAllowed = 'move';
        });
        card.addEventListener('dragend', () => {
          dragged = null;
          originZone = null;
          originNext = null;
          card.style.opacity = '1';
        });
      });

      zones.forEach(zone => {
        zone.addEventListener('dragover', (e) => {
          if (!canMoveTasks) return;
          e.preventDefault();
          if (!dragged) return;
          const after = getDragAfterElement(zone, e.clientY, dragged);
          if (!after) zone.appendChild(dragged);
          else zone.insertBefore(dragged, after);
        });
        zone.addEventListener('drop', async (e) => {
          if (!canMoveTasks) return;
          e.preventDefault();
          if (!dragged) return;
          const taskId = dragged.getAttribute('data-task-id');
          const fromStatusId = Number(dragged.getAttribute('data-status-id') || 0);
          const statusId = zone.getAttribute('data-status-id');
          const pid = Number(projSel.value || 0);
          try {
            if (fromStatusId !== Number(statusId)) {
              await apiFetch(`/api/tasks/${taskId}/change-status/`, { method: 'PATCH', body: JSON.stringify({ status_id: Number(statusId) }) });
              dragged.setAttribute('data-status-id', String(statusId));
            }
            await persistZoneOrder(zone, pid);
            if (originZone && originZone !== zone) await persistZoneOrder(originZone, pid);
            syncCounts();
            refreshNotifBadge();
          } catch (err) {
            if (originZone) {
              if (originNext && originNext.parentElement === originZone) originZone.insertBefore(dragged, originNext);
              else originZone.appendChild(dragged);
            }
            syncCounts();
            showToast(err.message, 'error');
          }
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
        const tasksForStatus = sortByStoredOrder((tasks || []).filter(t => t.status_id === s.id));
        tasksForStatus.forEach(t => zone.appendChild(el('div', { class: 'kanban-card', draggable: canMoveTasks ? true : false, 'data-card': '1', 'data-task-id': String(t.id), 'data-status-id': String(s.id) }, [
          el('div', { class: 'kanban-card-title' }, t.title),
          el('div', { class: 'kanban-card-meta' }, [el('span', { class: 'badge badge-dim' }, `P${t.priority}`), el('span', { class: 'mono' }, `#${t.id}`)]),
        ])));
        board.appendChild(el('div', { class: 'kanban-col glass' }, [
          el('div', { class: 'kanban-head' }, [el('div', { class: 'kanban-title' }, s.name), el('div', { class: 'kanban-count' }, String(tasksForStatus.length))]),
          zone,
        ]));
      });
      syncCounts();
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
      const titleInput = document.getElementById('taskTitleInput');
      const priorityInput = document.getElementById('taskPriority');
      const dueInput = document.getElementById('taskDue');
      clearManyInputErrors([titleInput, projectSel, statusSel, priorityInput, dueInput]);

      const title = (titleInput?.value || '').trim();
      if (!title) {
        setInputError(titleInput, t('required_title'));
        return showToast(t('required_title'), 'error');
      }
      if (title.length < 2 || title.length > 300) {
        setInputError(titleInput, 'длина: 2-300 символов');
        return showToast('заголовок: 2-300 символов', 'error');
      }

      const projectId = Number(projectSel.value || 0);
      if (!Number.isInteger(projectId) || projectId <= 0) {
        setInputError(projectSel, 'выберите проект');
        return showToast('проект обязателен', 'error');
      }

      const statusId = Number(statusSel.value || 0);
      if (!Number.isInteger(statusId) || statusId <= 0) {
        setInputError(statusSel, 'выберите статус');
        return showToast('статус обязателен', 'error');
      }

      const priorityNum = Number(priorityInput?.value || 0);
      if (!Number.isInteger(priorityNum) || priorityNum < 1 || priorityNum > 4) {
        setInputError(priorityInput, 'значение от 1 до 4');
        return showToast('приоритет должен быть от 1 до 4', 'error');
      }

      const payload = {
        project_id: projectId,
        status_id: statusId,
        title,
        description: (document.getElementById('taskDescInput')?.value || '').trim(),
        priority: priorityNum,
      };
      const due = dueInput?.value;
      if (due) {
        const dt = new Date(`${due}T00:00:00`);
        if (Number.isNaN(dt.getTime())) {
          setInputError(dueInput, 'некорректная дата');
          return showToast('проверь срок задачи', 'error');
        }
        payload.due_at = dt.toISOString();
      }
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
      const task = await apiFetch(`/api/tasks/${tid}/`);
      if (document.getElementById('taskMeta')) document.getElementById('taskMeta').textContent = `${t('task')} #${task.id} · ${task.project_key || (t('project') + ' ' + task.project_id)}`;
      if (document.getElementById('taskTitle')) document.getElementById('taskTitle').textContent = task.title;
      if (document.getElementById('taskStatus')) document.getElementById('taskStatus').textContent = task.status_name || String(task.status_id);
      if (document.getElementById('taskPriority')) document.getElementById('taskPriority').textContent = `P${task.priority}`;
      if (document.getElementById('taskDue')) document.getElementById('taskDue').textContent = fmtDate(task.due_at);
      if (document.getElementById('taskDesc')) document.getElementById('taskDesc').textContent = task.description || '';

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
      const daysRaw = String(daysSel.value || '14').trim();
      const daysNum = Number(daysRaw);
      const days = (Number.isInteger(daysNum) && daysNum >= 1 && daysNum <= 3650) ? String(daysNum) : '14';
      const qs = new URLSearchParams();
      if (pid) qs.set('project_id', pid);
      qs.set('days', days);
      return qs;
    }

    async function triggerExport(fmt) {
      const qs = buildQS();
      fmt = normalizeExportFormat(fmt);
      qs.set('format', fmt);
      try {
        await downloadFile(buildReportExportUrls(qs), `report.${fmt}`);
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

  async function loadAnalyticsAI() {
    const startEl = document.getElementById('aiStart');
    const endEl = document.getElementById('aiEnd');
    const roleSel = document.getElementById('aiRoleView');
    const wsSel = document.getElementById('aiWorkspace');
    const prSel = document.getElementById('aiProject');
    const userIdEl = document.getElementById('aiUserId');
    const reloadBtn = document.getElementById('aiReload');
    const roleBadge = document.getElementById('aiRoleBadge');
    const periodBadge = document.getElementById('aiPeriodBadge');
    const confBadge = document.getElementById('aiConfidenceBadge');
    const volBadge = document.getElementById('aiVolumeBadge');
    const warningsEl = document.getElementById('aiWarnings');
    const sectionsRoot = document.getElementById('aiSections');
    if (!startEl || !endEl || !wsSel || !prSel || !sectionsRoot) return;
    const isEn = (document.documentElement.lang || 'ru').toLowerCase().startsWith('en');
    const tr = (ru, en) => (isEn ? en : ru);
    const roleLabelMap = {
      owner: tr('владелец', 'owner'),
      admin: tr('админ', 'admin'),
      lead: tr('лид', 'lead'),
      user: tr('пользователь', 'user'),
    };
    const componentLabelMap = {
      impact: tr('вклад', 'impact'),
      reliability: tr('надёжность', 'reliability'),
      quality: tr('качество', 'quality'),
      flow: tr('поток', 'flow'),
      collaboration: tr('взаимодействие', 'collaboration'),
      initiative: tr('инициатива', 'initiative'),
    };
    const kpiLabelMap = {
      avg_utility_score: tr('средняя оценка полезности', 'average utility score'),
      on_time_pct: tr('в срок %', 'on-time %'),
      overdue_pct: tr('просрочка %', 'overdue %'),
      reopen_pct: tr('переоткрытия %', 'reopen %'),
      avg_cycle_days: tr('средний цикл (дни)', 'avg cycle (days)'),
    };

    function isoDateLocal(d) {
      const x = new Date(d.getTime() - d.getTimezoneOffset() * 60000);
      return x.toISOString().slice(0, 10);
    }

    function setDefaultDates() {
      const end = new Date();
      const start = new Date(end);
      start.setDate(start.getDate() - 13);
      if (!startEl.value) startEl.value = isoDateLocal(start);
      if (!endEl.value) endEl.value = isoDateLocal(end);
    }

    async function fillWorkspaces() {
      const list = await apiFetchList('/api/workspaces/');
      wsSel.innerHTML = '';
      wsSel.appendChild(el('option', { value: '' }, tr('все рабочие пространства', 'all workspaces')));
      (list || []).forEach(w => wsSel.appendChild(el('option', { value: String(w.id) }, w.name || `ws #${w.id}`)));
    }

    async function fillProjects() {
      const list = await apiFetch('/api/projects/');
      prSel.innerHTML = '';
      prSel.appendChild(el('option', { value: '' }, tr('все проекты', 'all projects')));
      (list || []).forEach(p => {
        const label = `${p.key || ''}${p.name ? ` — ${p.name}` : ''}`.trim() || `${tr('проект', 'project')} #${p.id}`;
        prSel.appendChild(el('option', { value: String(p.id), 'data-ws': String(p.workspace_id || '') }, label));
      });
    }

    function filterProjectsByWorkspace() {
      const ws = wsSel.value || '';
      Array.from(prSel.options || []).forEach((o, idx) => {
        if (idx === 0) {
          o.hidden = false;
          return;
        }
        const pws = o.getAttribute('data-ws') || '';
        o.hidden = !!ws && pws && pws !== ws;
      });
      if (prSel.selectedOptions && prSel.selectedOptions[0] && prSel.selectedOptions[0].hidden) {
        prSel.value = '';
      }
    }

    function buildQS() {
      const q = new URLSearchParams();
      if (startEl.value) q.set('start', startEl.value);
      if (endEl.value) q.set('end', endEl.value);
      if (roleSel && roleSel.value) q.set('role_view', roleSel.value);
      if (wsSel.value) q.set('workspace_id', wsSel.value);
      if (prSel.value) q.set('project_id', prSel.value);
      const uid = (userIdEl && userIdEl.value) ? String(userIdEl.value).trim() : '';
      if (uid) q.set('user_id', uid);
      return q;
    }

    function validateFilters() {
      clearManyInputErrors([startEl, endEl, userIdEl]);
      const start = String(startEl.value || '').trim();
      const end = String(endEl.value || '').trim();
      if (!start || !end) {
        if (!start) setInputError(startEl, 'обязательное поле');
        if (!end) setInputError(endEl, 'обязательное поле');
        return { ok: false, message: tr('укажи период', 'set period dates') };
      }
      const sdt = new Date(`${start}T00:00:00`);
      const edt = new Date(`${end}T00:00:00`);
      if (Number.isNaN(sdt.getTime()) || Number.isNaN(edt.getTime())) {
        if (Number.isNaN(sdt.getTime())) setInputError(startEl, tr('некорректная дата', 'invalid date'));
        if (Number.isNaN(edt.getTime())) setInputError(endEl, tr('некорректная дата', 'invalid date'));
        return { ok: false, message: tr('проверь даты периода', 'check period dates') };
      }
      if (sdt.getTime() > edt.getTime()) {
        setInputError(startEl, tr('дата начала позже конца', 'start must be before end'));
        setInputError(endEl, tr('дата конца раньше начала', 'end must be after start'));
        return { ok: false, message: tr('дата начала не может быть позже даты конца', 'start date cannot be after end date') };
      }
      const days = Math.floor((edt.getTime() - sdt.getTime()) / 86400000);
      if (days > 366) {
        setInputError(endEl, tr('максимум 367 дней', 'max 367 days'));
        return { ok: false, message: tr('слишком большой период, максимум 367 дней', 'period too long, max 367 days') };
      }
      const uid = (userIdEl && userIdEl.value) ? String(userIdEl.value).trim() : '';
      if (uid && !/^\d+$/.test(uid)) {
        setInputError(userIdEl, tr('только число', 'digits only'));
        return { ok: false, message: tr('user id должен быть числом', 'user id must be a number') };
      }
      return { ok: true, message: '' };
    }

    function renderWarnings(tabWarnings) {
      if (!warningsEl) return;
      warningsEl.innerHTML = '';
      const ws = Array.isArray(tabWarnings) ? tabWarnings : [];
      if (!ws.length) return;

      const tags = new Set();
      ws.forEach((w) => {
        const txt = String(w || '').toLowerCase();
        if (txt.includes('статус') || txt.includes('history')) tags.add('status');
        else if (txt.includes('блок') || txt.includes('blocked')) tags.add('blocked');
        else if (txt.includes('связ') || txt.includes('эпик') || txt.includes('спринт') || txt.includes('relation')) tags.add('relations');
        else if (txt.includes('мало задач') || txt.includes('low data') || txt.includes('нет данных')) tags.add('volume');
      });
      const list = Array.from(tags);
      if (!list.length) {
        warningsEl.appendChild(el('div', { class: 'alert ai-warning-item' }, tr('Есть ограничения в данных за период.', 'There are data limitations for this period.')));
        return;
      }
      list.slice(0, 3).forEach((tag) => {
        let msg = '';
        if (tag === 'status') msg = tr('Нет истории статусов: часть метрик недоступна.', 'No status history: some metrics are unavailable.');
        if (tag === 'blocked') msg = tr('Нет событий блокировки: часть метрик ограничена.', 'No blocked events: some metrics are limited.');
        if (tag === 'relations') msg = tr('Нет связей задач: расширенные метрики ограничены.', 'No task relations: advanced metrics are limited.');
        if (tag === 'volume') msg = tr('Мало данных за период, точность снижена.', 'Low data volume in period, confidence is reduced.');
        if (msg) warningsEl.appendChild(el('div', { class: 'alert alert-danger ai-warning-item' }, msg));
      });
    }

    function fmtVal(v) {
      if (v == null) return '—';
      if (typeof v === 'number') {
        if (Number.isInteger(v)) return String(v);
        return String(Math.round(v * 100) / 100);
      }
      return String(v);
    }

    function renderOverview(section) {
      const card = el('div', { class: 'card glass ai-section' }, []);
      card.appendChild(el('div', { class: 'card-title' }, tr('Обзор', 'Overview')));
      const kpiGrid = el('div', { class: 'grid4 ai-kpi-grid' }, []);
      (section.kpis || []).forEach((k) => {
        kpiGrid.appendChild(el('div', { class: 'card glass ai-mini-card' }, [
          el('div', { class: 'card-label muted' }, kpiLabelMap[k.id] || k.label || k.id || 'kpi'),
          el('div', { class: 'card-value' }, fmtVal(k.value)),
          el('div', { class: 'card-line' }),
        ]));
      });
      card.appendChild(kpiGrid);
      const insights = el('div', { class: 'list mt8' }, []);
      (section.insights || []).forEach((i) => insights.appendChild(el('div', { class: 'list-item' }, i)));
      if (!insights.children.length) insights.appendChild(el('div', { class: 'muted' }, tr('Нет наблюдений', 'No insights')));
      card.appendChild(insights);
      return card;
    }

    function renderHeatmap(section) {
      const card = el('div', { class: 'card glass ai-section' }, []);
      card.appendChild(el('div', { class: 'card-title' }, tr('Тепловая карта', 'Heatmap')));
      const wrap = el('div', { class: 'table-wrap' }, []);
      const table = el('table', { class: 'table ai-heatmap-table' }, []);
      const thead = el('thead', {}, []);
      const thr = el('tr', {}, [el('th', {}, tr('пользователь', 'user'))]);
      (section.cols || []).forEach((c) => thr.appendChild(el('th', { class: 'mono' }, c.label || '—')));
      thead.appendChild(thr);
      table.appendChild(thead);

      const tbody = el('tbody', {}, []);
      const matrix = section.matrix || [];
      const maxCell = Math.max(1, ...matrix.flatMap((r) => r.map((x) => Number(x || 0))));
      (section.rows || []).forEach((r, ridx) => {
        const tr = el('tr', {}, [el('td', { class: 'mono' }, r.label || `u#${r.id}`)]);
        const vals = matrix[ridx] || [];
        vals.forEach((v) => {
          const num = Number(v || 0);
          const alpha = 0.08 + (0.72 * (num / maxCell));
          const td = el('td', { class: 'mono ai-heatmap-cell' }, String(num));
          td.style.background = `rgba(0,229,255,${alpha.toFixed(3)})`;
          tr.appendChild(td);
        });
        tbody.appendChild(tr);
      });
      if (!(section.rows || []).length) {
        tbody.appendChild(el('tr', {}, el('td', { class: 'muted', colSpan: Math.max(2, (section.cols || []).length + 1) }, tr('нет данных', 'no data'))));
      }
      table.appendChild(tbody);
      wrap.appendChild(table);
      card.appendChild(wrap);

      const btl = section.bottlenecks || [];
      if (btl.length) {
        const list = el('div', { class: 'list mt8' }, []);
        btl.forEach((b) => list.appendChild(el('div', { class: 'list-item' }, [
          el('div', { class: 'pill' }, b.status || '—'),
          el('div', { class: 'list-text' }, `${tr('накоплено', 'queued')}: ${b.count || 0}`),
        ])));
        card.appendChild(list);
      }
      return card;
    }

    function renderUserScores(section) {
      const card = el('div', { class: 'card glass ai-section' }, []);
      card.appendChild(el('div', { class: 'card-title' }, tr('Оценки пользователей', 'User Scores')));
      const wrap = el('div', { class: 'table-wrap' }, []);
      const table = el('table', { class: 'table' }, []);
      table.appendChild(el('thead', {}, el('tr', {}, [
        el('th', {}, tr('пользователь', 'user')),
        el('th', { class: 'mono' }, tr('полезность', 'utility')),
        el('th', { class: 'mono' }, tr('уверенность', 'confidence')),
        el('th', {}, tr('компоненты', 'components')),
        el('th', {}, tr('плюсы', 'plus')),
        el('th', {}, tr('минусы', 'minus')),
      ])));
      const tbody = el('tbody', {}, []);
      (section.rows || []).forEach((r) => {
        const comp = r.components || {};
        const ctext = Object.keys(comp)
          .map((k) => `${componentLabelMap[k] || k}:${comp[k] == null ? '—' : fmtVal(comp[k])}`)
          .join(' · ');
        tbody.appendChild(el('tr', {}, [
          el('td', {}, r.user || `u#${r.user_id}`),
          el('td', { class: 'mono' }, fmtVal(r.utility_score)),
          el('td', { class: 'mono' }, fmtVal(r.confidence)),
          el('td', { class: 'muted' }, ctext),
          el('td', {}, (r.top_plus_reasons || []).join(' ')),
          el('td', {}, (r.top_minus_reasons || []).join(' ')),
        ]));
      });
      if (!(section.rows || []).length) {
        tbody.appendChild(el('tr', {}, el('td', { class: 'muted', colSpan: 6 }, tr('нет данных', 'no data'))));
      }
      table.appendChild(tbody);
      wrap.appendChild(table);
      card.appendChild(wrap);
      return card;
    }

    function renderAnomalies(section) {
      const card = el('div', { class: 'card glass ai-section' }, []);
      card.appendChild(el('div', { class: 'card-title' }, tr('Аномалии', 'Anomalies')));
      const list = el('div', { class: 'list' }, []);
      (section.items || []).forEach((it) => {
        const sev = String(it.severity || 'low').toLowerCase();
        const sevCls = sev === 'high' ? 'badge-urgent' : (sev === 'med' ? 'badge-high' : 'badge-dim');
        const sevLabel = sev === 'high'
          ? tr('высокая', 'high')
          : (sev === 'med' ? tr('средняя', 'medium') : tr('низкая', 'low'));
        list.appendChild(el('div', { class: 'list-item' }, [
          el('div', { class: `badge ${sevCls}` }, sevLabel),
          el('div', { class: 'list-text' }, [
            el('div', {}, it.title || '—'),
            el('div', { class: 'muted mono' }, `${it.evidence?.metric || tr('метрика', 'metric')}: ${fmtVal(it.evidence?.value)} (Δ ${fmtVal(it.evidence?.delta)})`),
          ]),
        ]));
      });
      if (!list.children.length) list.appendChild(el('div', { class: 'muted' }, tr('Аномалий не найдено', 'No anomalies found')));
      card.appendChild(list);
      return card;
    }

    function renderForecasts(section) {
      const card = el('div', { class: 'card glass ai-section' }, []);
      card.appendChild(el('div', { class: 'card-title' }, tr('Прогнозы', 'Forecasts')));
      card.appendChild(el('div', { class: 'muted mono', style: 'margin-bottom:8px' }, `${tr('статус прогноза', 'forecast status')}: ${section.forecast_status || '—'}`));
      const wrap = el('div', { class: 'table-wrap' }, []);
      const table = el('table', { class: 'table' }, []);
      table.appendChild(el('thead', {}, el('tr', {}, [
        el('th', {}, tr('проект', 'project')),
        el('th', { class: 'mono' }, tr('открыто', 'open')),
        el('th', { class: 'mono' }, tr('пропускная способность/день', 'throughput/day')),
        el('th', { class: 'mono' }, tr('дней до ETA', 'eta days')),
        el('th', { class: 'mono' }, tr('дата ETA', 'eta date')),
        el('th', {}, tr('статус', 'status')),
      ])));
      const tbody = el('tbody', {}, []);
      (section.items || []).forEach((x) => {
        tbody.appendChild(el('tr', {}, [
          el('td', {}, `${x.project_key || ''} ${x.project_name || ''}`.trim() || `${tr('проект', 'project')} #${x.project_id}`),
          el('td', { class: 'mono' }, fmtVal(x.open_tasks)),
          el('td', { class: 'mono' }, fmtVal(x.throughput_per_day)),
          el('td', { class: 'mono' }, fmtVal(x.eta_days)),
          el('td', { class: 'mono' }, fmtVal(x.eta_date)),
          el('td', {}, x.forecast_status || '—'),
        ]));
      });
      if (!(section.items || []).length) tbody.appendChild(el('tr', {}, el('td', { class: 'muted', colSpan: 6 }, tr('нет данных', 'no data'))));
      table.appendChild(tbody);
      wrap.appendChild(table);
      card.appendChild(wrap);
      return card;
    }

    function renderDataQuality(section) {
      const card = el('div', { class: 'card glass ai-section' }, []);
      card.appendChild(el('div', { class: 'card-title' }, tr('Качество данных', 'Data quality')));

      const miss = section.missing || {};
      card.appendChild(el('div', { class: 'chips', style: 'margin-bottom:10px' }, [
        el('span', { class: 'chip mono' }, `${tr('без дедлайна', 'without due date')}: ${fmtVal(miss.due_at_missing)}`),
        el('span', { class: 'chip mono' }, `${tr('без старта (выполн.)', 'done without start')}: ${fmtVal(miss.started_at_missing_done)}`),
        el('span', { class: 'chip mono' }, `${tr('без завершения (выполн.)', 'done without completion')}: ${fmtVal(miss.completed_at_missing_done)}`),
        el('span', { class: 'chip mono' }, `${tr('некорр. приоритет', 'invalid priority')}: ${fmtVal(miss.priority_invalid)}`),
      ]));

      const creators = section.creators_with_gaps || [];
      const wrap = el('div', { class: 'table-wrap' }, []);
      const table = el('table', { class: 'table' }, []);
      table.appendChild(el('thead', {}, el('tr', {}, [
        el('th', {}, tr('автор', 'creator')),
        el('th', { class: 'mono' }, tr('проблемных задач', 'bad tasks')),
      ])));
      const tbody = el('tbody', {}, []);
      creators.forEach((c) => tbody.appendChild(el('tr', {}, [
        el('td', {}, c.username || `u#${c.user_id}`),
        el('td', { class: 'mono' }, fmtVal(c.bad_tasks_count)),
      ])));
      if (!creators.length) tbody.appendChild(el('tr', {}, el('td', { class: 'muted', colSpan: 2 }, tr('нет данных', 'no data'))));
      table.appendChild(tbody);
      wrap.appendChild(table);
      card.appendChild(wrap);

      const rec = el('div', { class: 'list mt8' }, []);
      (section.recommendations || []).forEach((r) => rec.appendChild(el('div', { class: 'list-item' }, r)));
      card.appendChild(rec);
      return card;
    }

    function renderActions(section) {
      const card = el('div', { class: 'card glass ai-section' }, []);
      card.appendChild(el('div', { class: 'card-title' }, tr('Действия', 'Actions')));
      const list = el('div', { class: 'list' }, []);
      (section.items || []).forEach((a) => list.appendChild(el('div', { class: 'list-item' }, [
        el('div', { class: 'list-text' }, [
          el('div', {}, a.action || '—'),
          el('div', { class: 'muted' }, a.expected_effect || ''),
        ]),
      ])));
      if (!list.children.length) list.appendChild(el('div', { class: 'muted' }, tr('нет рекомендаций', 'no recommendations')));
      card.appendChild(list);
      return card;
    }

    function renderPersonal(section) {
      const card = el('div', { class: 'card glass ai-section' }, []);
      card.appendChild(el('div', { class: 'card-title' }, tr('Личный отчёт', 'Personal report')));
      const insights = el('div', { class: 'list' }, []);
      (section.insights || []).forEach((x) => insights.appendChild(el('div', { class: 'list-item' }, x)));
      card.appendChild(insights);

      const sug = el('div', { class: 'list mt8' }, []);
      (section.suggestions || []).forEach((x) => sug.appendChild(el('div', { class: 'list-item' }, x)));
      card.appendChild(sug);

      const wrap = el('div', { class: 'table-wrap mt8' }, []);
      const table = el('table', { class: 'table' }, []);
      table.appendChild(el('thead', {}, el('tr', {}, [
        el('th', { class: 'mono' }, tr('задача', 'task')),
        el('th', {}, tr('название', 'title')),
        el('th', { class: 'mono' }, tr('приоритет', 'priority')),
        el('th', { class: 'mono' }, tr('срок', 'due')),
        el('th', {}, tr('причина', 'reason')),
      ])));
      const tbody = el('tbody', {}, []);
      (section.plan || []).forEach((p) => tbody.appendChild(el('tr', {}, [
        el('td', { class: 'mono' }, `#${fmtVal(p.task_id)}`),
        el('td', {}, p.title || ''),
        el('td', { class: 'mono' }, fmtVal(p.priority)),
        el('td', { class: 'mono' }, fmtVal(p.due_at)),
        el('td', {}, p.reason || ''),
      ])));
      if (!(section.plan || []).length) tbody.appendChild(el('tr', {}, el('td', { class: 'muted', colSpan: 5 }, tr('план пуст', 'plan is empty'))));
      table.appendChild(tbody);
      wrap.appendChild(table);
      card.appendChild(wrap);
      return card;
    }

    function renderSection(section) {
      const kind = String(section.kind || '').toLowerCase();
      if (kind === 'overview') return renderOverview(section);
      if (kind === 'heatmap') return renderHeatmap(section);
      if (kind === 'table') return renderUserScores(section);
      if (kind === 'list') return renderAnomalies(section);
      if (kind === 'forecasts') return renderForecasts(section);
      if (kind === 'data_quality') return renderDataQuality(section);
      if (kind === 'actions') return renderActions(section);
      if (kind === 'personal') return renderPersonal(section);
      const fallback = el('div', { class: 'card glass ai-section' }, []);
      fallback.appendChild(el('div', { class: 'card-title' }, section.title || section.id || tr('секция', 'section')));
      fallback.appendChild(el('pre', { class: 'muted', style: 'white-space:pre-wrap' }, JSON.stringify(section, null, 2)));
      return fallback;
    }

    async function render() {
      try {
        const valid = validateFilters();
        if (!valid.ok) {
          sectionsRoot.innerHTML = '';
          sectionsRoot.appendChild(el('div', { class: 'card glass' }, [
            el('div', { class: 'alert alert-danger' }, valid.message || tr('проверь фильтры', 'check filters')),
          ]));
          return;
        }
        sectionsRoot.innerHTML = `<div class="card glass"><div class="muted">${tr('загрузка...', 'loading...')}</div></div>`;
        const q = buildQS();
        const data = await apiFetch(`/api/ai-analytics/?${q.toString()}`);
        const tab = data.tab || {};
        const meta = data.meta || {};

        if (roleBadge) {
          const roleCode = String(tab.role_view || '');
          const roleLabel = roleLabelMap[roleCode] || roleCode || '—';
          roleBadge.textContent = `${tr('роль', 'role')}: ${roleLabel}`;
        }
        if (periodBadge) {
          const p = tab.period || {};
          periodBadge.textContent = `${tr('период', 'period')}: ${p.start || '—'} → ${p.end || '—'} (${p.timezone || 'UTC'})`;
        }
        if (confBadge) confBadge.textContent = `${tr('уверенность', 'confidence')}: ${fmtVal(meta.confidence_global)}`;
        if (volBadge) {
          const v = meta.data_volume || {};
          if (isEn) {
            volBadge.textContent = `data: tasks ${fmtVal(v.tasks)}, users ${fmtVal(v.users)}, comments ${fmtVal(v.comments)}, history ${fmtVal(v.history_events)}`;
          } else {
            volBadge.textContent = `данные: задачи ${fmtVal(v.tasks)}, пользователи ${fmtVal(v.users)}, комментарии ${fmtVal(v.comments)}, история ${fmtVal(v.history_events)}`;
          }
        }
        renderWarnings(tab.warnings);

        sectionsRoot.innerHTML = '';
        const sections = tab.sections || [];
        sections.forEach((s) => sectionsRoot.appendChild(renderSection(s)));
        if (!sectionsRoot.children.length) {
          sectionsRoot.appendChild(el('div', { class: 'card glass' }, el('div', { class: 'muted' }, tr('разделов нет', 'no sections'))));
        }
      } catch (e) {
        sectionsRoot.innerHTML = '';
        sectionsRoot.appendChild(el('div', { class: 'card glass' }, [
          el('div', { class: 'alert alert-danger' }, e.message || tr('не удалось загрузить ИИ-аналитику', 'failed to load AI analytics')),
        ]));
        showToast(e.message || tr('ошибка ИИ-аналитики', 'AI analytics error'), 'error');
      }
    }

    setDefaultDates();
    await Promise.all([fillWorkspaces(), fillProjects()]);
    filterProjectsByWorkspace();
    await render();

    if (reloadBtn) reloadBtn.onclick = render;
    if (startEl) startEl.onchange = render;
    if (endEl) endEl.onchange = render;
    if (roleSel) roleSel.onchange = render;
    if (wsSel) wsSel.onchange = () => { filterProjectsByWorkspace(); render(); };
    if (prSel) prSel.onchange = render;
  }

  async function loadSettings() {
    const form = document.getElementById('settingsForm') || document.querySelector('form');
    if (!form) return;
    // In this project the settings page uses a regular Django POST (CSRF, redirect, i18n apply).
    // Do not hijack it with fetch.
    if (String(form.method || '').toLowerCase() === 'post') {
      return;
    }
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


  // Export page loaders
  NEO.pages = {
    loadDashboard,
    loadProjectsList,
    loadProjectDetail,
    loadNotificationsPage,
    loadTasksList,
    loadKanban,
    loadTaskCreate,
    loadTaskDetail,
    loadSearch,
    loadAnalytics,
    loadAnalyticsAI,
    loadSettings,
    loadCalendar,
    loadProfile,
    loadAdminPanel,
  };
  NEO.openKanbanColumnsSettings = openKanbanColumnsSettings;
})();
