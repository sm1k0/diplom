from rest_framework.routers import DefaultRouter

from .views import ProjectRoleViewSet, ProjectViewSet

router = DefaultRouter()
router.register(r'roles', ProjectRoleViewSet, basename='project-role')
router.register(r'', ProjectViewSet, basename='project')

urlpatterns = router.urls
