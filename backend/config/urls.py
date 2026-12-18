"""Rutas iniciales de administración, autenticación y documentación."""

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.permissions import AllowAny
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from usuarios.auth_views import CurrentUserView
from pedidos.qr_views import QRCreateOrderView, QRMenuView, QROrderTrackingView
from config.health import health_check
from config.reportes import ResumenReportesView

urlpatterns = [
    path("health/", health_check, name="health-check"),
    path("api/catalogo/", include("catalogo.urls")),
    path("api/operacion/", include("operacion.urls")),
    path("api/pedidos/", include("pedidos.urls")),
    path("api/qr/mesas/<uuid:mesa_token>/menu/", QRMenuView.as_view(), name="qr-menu"),
    path("api/qr/mesas/<uuid:mesa_token>/pedidos/", QRCreateOrderView.as_view(), name="qr-create-order"),
    path("api/qr/seguimiento/<uuid:tracking_token>/", QROrderTrackingView.as_view(), name="qr-order-tracking"),
    path("api/comandas/", include("comandas.urls")),
    path("api/caja/", include("caja.urls")),
    path("api/usuarios/", include("usuarios.urls")),
    path("api/reportes/resumen/", ResumenReportesView.as_view(), name="reportes-resumen"),
    path("admin/", admin.site.urls),
    path("api/auth/token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/auth/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("api/auth/me/", CurrentUserView.as_view(), name="current_user"),
    path("api/schema/", SpectacularAPIView.as_view(permission_classes=[AllowAny]), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema", permission_classes=[AllowAny]), name="swagger-ui"),
]
