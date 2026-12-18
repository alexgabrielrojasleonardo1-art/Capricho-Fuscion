from rest_framework.routers import DefaultRouter

from .views import RolViewSet, UsuarioViewSet

router = DefaultRouter()
router.register("usuarios", UsuarioViewSet, basename="usuario")
router.register("roles", RolViewSet, basename="rol")

urlpatterns = router.urls
