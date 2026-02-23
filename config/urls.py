from django.contrib import admin
from django.urls import include, path
from reports.views import ExportView
from reports.ai_views import AIAnalyticsView
from django.conf import settings
from django.conf.urls.static import static

handler400 = 'siteui.error_views.error_400'
handler403 = 'siteui.error_views.error_403'
handler404 = 'siteui.error_views.error_404'
handler500 = 'siteui.error_views.error_500'

urlpatterns = [
    path('', include('siteui.urls')),
    path('i18n/', include('django.conf.urls.i18n')),
    path('admin/', admin.site.urls),
    path('api/auth/', include('accounts.urls')),
    path('api/workspaces/', include('workspaces.urls')),
    path('api/projects/', include('projects.urls')),
    path('api/tasks/', include('tasks.urls')),
    path('api/chat/', include('chat.urls')),
    path('api/notifications/', include('notifications.urls')),
    path('api/audit/', include('audit.urls')),
    # dedicated AI analytics endpoint (stable alias)
    path('api/ai-analytics/', AIAnalyticsView.as_view(), name='ai_analytics_root'),
    path('api/ai-analytics', AIAnalyticsView.as_view(), name='ai_analytics_root_noslash'),
    # stable files-export aliases (new primary path)
    path('api/files/reports/export/', ExportView.as_view(), name='files_reports_export'),
    path('api/files/reports/export', ExportView.as_view(), name='files_reports_export_noslash'),
    # hard alias for export (prevents 404 if client caches old urls)
    path('api/reports/export/', ExportView.as_view(), name='reports_export'),
    path('api/reports/export', ExportView.as_view(), name='reports_export_noslash'),
    path('api/reports/', include('reports.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
