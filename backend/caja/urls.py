from rest_framework.routers import DefaultRouter

from .views import CajaViewSet, PagoViewSet

router = DefaultRouter()
router.register("cajas", CajaViewSet, basename="caja")
router.register("pagos", PagoViewSet, basename="pago")

urlpatterns = router.urls
