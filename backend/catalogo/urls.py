from rest_framework.routers import DefaultRouter

from .views import CategoriaViewSet, EstacionPreparacionViewSet, ProductoViewSet

router = DefaultRouter()
router.register("categorias", CategoriaViewSet, basename="categoria")
router.register("productos", ProductoViewSet, basename="producto")
router.register("estaciones", EstacionPreparacionViewSet, basename="estacion")

urlpatterns = router.urls
