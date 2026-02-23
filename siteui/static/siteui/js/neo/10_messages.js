(function () {
  const NEO = window.NEO || (window.NEO = {});
  const { el, fmtTime, apiFetch, apiFetchList, showToast, modalOpen, modalClose, qs } = NEO;

// Chat WS (messages page)
// -----------------------------
function initChatWS() {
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

  function avatarInitial(value) {
    const text = String(value || '').trim();
    if (!text) return '?';
    return text.slice(0, 1).toUpperCase();
  }

  function renderAvatarNode(name, avatarUrl, extraClass) {
    const avatar = el('div', { class: `avatar ${extraClass || ''}`.trim() });
    const safeUrl = normalizeAvatarUrl(avatarUrl);
    if (safeUrl) {
      avatar.appendChild(el('img', { src: safeUrl, alt: name || 'avatar', loading: 'lazy' }));
    } else {
      avatar.textContent = avatarInitial(name);
    }
    return avatar;
  }

  function scrollMessagesToBottom() {
    chatMessages.scrollTop = chatMessages.scrollHeight;
  }

  function appendBubble(msg) {
    const me = window.__USER_ID && msg.sender_id === window.__USER_ID;
    const senderName = msg.sender_display_name || msg.sender_username || 'system';
    const senderAvatarUrl = msg.sender_avatar_url || (me ? window.__USER_AVATAR_URL : '');
    const bubble = el('div', { class: 'bubble' + (me ? ' me' : '') }, [
      el('div', { class: 'bubble-head' }, [
        el('div', { class: 'bubble-author' }, [
          renderAvatarNode(senderName, senderAvatarUrl, 'avatar-sm'),
          el('div', { class: 'badge badge-dim' }, senderName),
        ]),
        el('div', { class: 'muted mono' }, msg.created_at ? fmtTime(msg.created_at) : ''),
      ]),
        el('div', { class: 'bubble-body' }, msg.body || ''),
    ]);
    chatMessages.appendChild(bubble);
    scrollMessagesToBottom();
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

  // Keep latest message near the compose area on first render.
  requestAnimationFrame(scrollMessagesToBottom);
}

// -----------------------------
// Direct dialogs (messages page)
// -----------------------------
function initDirectDialogsUI() {
  const btn = document.getElementById('newDirectBtn');
  if (!btn) return;

  btn.onclick = async () => {
    try {
      // Workspaces endpoint may be paginated. Always unwrap to a plain list.
      const workspaces = await apiFetchList('/api/workspaces/');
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
}
;

// -----------------------------

  // Export + init
  NEO.initChatWS = initChatWS;
  NEO.initDirectDialogsUI = initDirectDialogsUI;

  initChatWS();
  initDirectDialogsUI();
})();
