(function () {
  const NEO = window.NEO || (window.NEO = {});
  const pageRoot = document.getElementById('pageRoot');
  const page = pageRoot ? pageRoot.dataset.page : null;
  NEO.pageRoot = pageRoot;
  NEO.page = page;

  (async function () {
    if (!page) return;
    const p = NEO.pages || {};
    if (page === 'dashboard' && p.loadDashboard) await p.loadDashboard();
    if (page === 'projects-list' && p.loadProjectsList) await p.loadProjectsList();
    if (page === 'project-detail' && p.loadProjectDetail) await p.loadProjectDetail();
    if (page === 'notifications' && p.loadNotificationsPage) await p.loadNotificationsPage();
    if (page === 'tasks-list' && p.loadTasksList) await p.loadTasksList();
    // templates historically used data-page="tasks-kanban".
    // keep backward compatibility so Kanban always initializes.
    if ((page === 'kanban' || page === 'tasks-kanban') && p.loadKanban) await p.loadKanban();
    if (page === 'task-create' && p.loadTaskCreate) await p.loadTaskCreate();
    if (page === 'task-detail' && p.loadTaskDetail) await p.loadTaskDetail();
    if (page === 'search' && p.loadSearch) await p.loadSearch();
    if (page === 'analytics' && p.loadAnalytics) await p.loadAnalytics();
    if (page === 'analytics-ai' && p.loadAnalyticsAI) await p.loadAnalyticsAI();
    if (page === 'settings' && p.loadSettings) await p.loadSettings();
    if (page === 'calendar' && p.loadCalendar) await p.loadCalendar();
    if (page === 'profile' && p.loadProfile) await p.loadProfile();
    if (page === 'admin-panel' && p.loadAdminPanel) await p.loadAdminPanel();
  })().catch((e) => {
    console.error('[neo boot]', e);
    if (NEO.showToast) NEO.showToast(e.message || 'ошибка загрузки страницы', 'error');
  });
})();
