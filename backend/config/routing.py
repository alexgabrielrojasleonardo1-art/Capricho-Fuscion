"""Rutas WebSocket operativas."""

from django.urls import path

from comandas.consumers import ComandaConsumer

websocket_urlpatterns = [
    path("ws/comandas/", ComandaConsumer.as_asgi(), name="ws-comandas"),
]
