"""Autenticación JWT para WebSockets mediante subprotocolo bearer.<token>."""

from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.tokens import AccessToken


@database_sync_to_async
def _user_for_token(raw_token):
    try:
        token = AccessToken(raw_token)
        user_id = token.get("user_id")
        if user_id is None:
            return AnonymousUser()
        return get_user_model().objects.get(pk=user_id, is_active=True)
    except Exception:
        return AnonymousUser()


class JWTSubprotocolAuthMiddleware:
    """Lee el JWT sin ponerlo en URL, logs de access ni parámetros de consulta."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        scope = dict(scope)
        token = next(
            (protocol[len("bearer."):] for protocol in scope.get("subprotocols", [])
             if protocol.startswith("bearer.")),
            None,
        )
        scope["user"] = await _user_for_token(token) if token else AnonymousUser()
        await self.app(scope, receive, send)
