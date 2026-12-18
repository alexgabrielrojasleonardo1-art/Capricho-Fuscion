from channels.generic.websocket import AsyncJsonWebsocketConsumer
from channels.db import database_sync_to_async

from usuarios.models import CodigoRol


class ComandaConsumer(AsyncJsonWebsocketConsumer):
    """Emite avisos operativos; PostgreSQL sigue siendo la fuente de estado."""

    async def connect(self):
        self.user = self.scope.get("user")
        if not getattr(self.user, "is_authenticated", False):
            await self.close(code=4401)
            return
        roles = await self._active_roles()
        if not roles or not roles.intersection({
            CodigoRol.PROPIETARIO, CodigoRol.GERENTE, CodigoRol.SUPERVISOR,
            CodigoRol.MOZO, CodigoRol.COCINA, CodigoRol.BARRA,
        }):
            await self.close(code=4403)
            return
        if not await self._can_view():
            await self.close(code=4403)
            return

        self.groups = []
        if roles.intersection({CodigoRol.PROPIETARIO, CodigoRol.GERENTE, CodigoRol.SUPERVISOR}):
            self.groups.append("comandas.supervisores")
        if CodigoRol.COCINA in roles:
            self.groups.append("comandas.estacion.cocina")
        if CodigoRol.BARRA in roles:
            self.groups.append("comandas.estacion.barra")
        if CodigoRol.MOZO in roles:
            self.groups.append(f"comandas.mozo.{self.user.pk}")
        for group in self.groups:
            await self.channel_layer.group_add(group, self.channel_name)

        offered = self.scope.get("subprotocols", [])
        await self.accept("capricho.v1" if "capricho.v1" in offered else None)

    async def disconnect(self, close_code):
        for group in getattr(self, "groups", []):
            await self.channel_layer.group_discard(group, self.channel_name)

    async def receive_json(self, content, **kwargs):
        # El socket es de notificación. Las acciones siempre pasan por endpoints REST autorizados.
        await self.send_json({"tipo": "error", "detalle": "Usa la API REST para modificar comandas."})

    async def comanda_evento(self, event):
        await self.send_json(event["data"])

    @database_sync_to_async
    def _active_roles(self):
        return set(self.user.roles_asignados.filter(activo=True).values_list("rol__codigo", flat=True))

    @database_sync_to_async
    def _can_view(self):
        return self.user.is_superuser or self.user.has_perm("comandas.view_comanda")
