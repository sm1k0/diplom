(function () {
  const NEO = window.NEO || (window.NEO = {});
  const { apiFetch, showToast } = NEO;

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

  // Export
  NEO.refreshNotifBadge = refreshNotifBadge;
  NEO.connectNotifWS = connectNotifWS;
})();
