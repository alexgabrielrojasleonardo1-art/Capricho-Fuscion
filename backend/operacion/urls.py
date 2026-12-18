from rest_framework.routers import DefaultRouter

from .views import AtencionViewSet, MesaViewSet

router = DefaultRouter()
router.register("mesas", MesaViewSet, basename="mesa")
router.register("atenciones", AtencionViewSet, basename="atencion")

urlpatterns = router.urls
