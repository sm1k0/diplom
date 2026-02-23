from django.urls import path

from .views import ChartsView, SearchView, SummaryView, ExportView
from .ai_views import AIAnalyticsView

urlpatterns = [
    path('summary/', SummaryView.as_view(), name='summary'),
    path('search/', SearchView.as_view(), name='search'),
    path('charts/', ChartsView.as_view(), name='charts'),
    path('ai-analytics/', AIAnalyticsView.as_view(), name='ai_analytics'),
    path('ai-analytics', AIAnalyticsView.as_view(), name='ai_analytics_noslash'),
    path('export/', ExportView.as_view(), name='export'),
    path('export', ExportView.as_view(), name='export_noslash'),
]
