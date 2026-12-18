from rest_framework.routers import DefaultRouter

from .views import ComandaViewSet

router = DefaultRouter()
router.register("", ComandaViewSet, basename="comanda")

urlpatterns = router.urls
