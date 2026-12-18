"""Punto de entrada ASGI para HTTP y WebSockets."""

import os

from channels.routing import ProtocolTypeRouter, URLRouter
from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

django_asgi_app = get_asgi_application()

from config.routing import websocket_urlpatterns  # noqa: E402
from comandas.middleware import JWTSubprotocolAuthMiddleware  # noqa: E402

application = ProtocolTypeRouter({
    "http": django_asgi_app,
    "websocket": JWTSubprotocolAuthMiddleware(URLRouter(websocket_urlpatterns)),
})
