import uuid
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied
from asgiref.sync import async_to_sync
from asgiref.testing import ApplicationCommunicator
from channels.layers import get_channel_layer
from django.test import TestCase, TransactionTestCase, override_settings
from rest_framework_simplejwt.tokens import AccessToken
from rest_framework.test import APIClient

from catalogo.models import Categoria, EstacionPreparacion, ModalidadPreparacion, Producto
from operacion.models import Atencion, EstadoAtencion, EstadoMesa, Mesa
from pedidos.models import EstadoPedido, Pedido
from usuarios.models import CodigoRol, Rol, UsuarioRol

from .models import Comanda, ComandaItem, EstadoComanda
from .middleware import JWTSubprotocolAuthMiddleware
from config.routing import websocket_urlpatterns
from channels.routing import URLRouter


class ComandaAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(username="comandas-admin")
        self.mozo = User.objects.create_user(username="comandas-mozo")
        self.cocina = User.objects.create_user(username="comandas-cocina")
        self.barra = User.objects.create_user(username="comandas-barra")
        self.other_mozo = User.objects.create_user(username="comandas-otro-mozo")
        self._role(self.mozo, CodigoRol.MOZO, "pedidos", "view_pedido", "add_pedido", "change_pedido",
                   "cancel_pedido", "deliver_pedido", "view_comanda", "deliver_comanda")
        Rol.objects.get(codigo=CodigoRol.MOZO).permisos.add(*Permission.objects.filter(
            content_type__app_label="comandas", codename__in=("view_comanda", "deliver_comanda")
        ))
        self._role(self.cocina, CodigoRol.COCINA, "comandas", "view_comanda", "advance_comanda")
        self._role(self.barra, CodigoRol.BARRA, "comandas", "view_comanda", "advance_comanda")
        self._role(self.other_mozo, CodigoRol.MOZO, "pedidos", "view_pedido", "add_pedido", "change_pedido",
                   "cancel_pedido", "deliver_pedido", "view_comanda", "deliver_comanda")
        self.client = APIClient()

        self.mesa = Mesa.objects.create(numero=901, capacidad=4, estado=EstadoMesa.OCUPADA, mozo_asignado=self.mozo)
        self.atencion = Atencion.objects.create(mesa=self.mesa, mozo=self.mozo, iniciada_por=self.mozo)
        self.categoria = Categoria.objects.create(nombre="Comandas API")
        self.cocina_station = EstacionPreparacion.objects.get(codigo="COCINA")
        self.barra_station = EstacionPreparacion.objects.get(codigo="BARRA")
        self.plato = Producto.objects.create(
            categoria=self.categoria, nombre="Sopa", precio=Decimal("10.00"),
            modalidad_preparacion=ModalidadPreparacion.POR_ESTACION,
        )
        self.plato.estaciones.add(self.cocina_station)

    def _role(self, user, code, app, *codenames):
        role, _ = Rol.objects.get_or_create(codigo=code)
        role.permisos.add(*Permission.objects.filter(content_type__app_label=app, codename__in=codenames))
        UsuarioRol.asignar(actor=self.admin, usuario=user, rol=role)

    def _create_order(self, user=None):
        self.client.force_authenticate(user or self.mozo)
        return self.client.post(
            "/api/pedidos/",
            {"atencion": self.atencion.pk,
             "lineas": [{"producto": self.plato.pk, "cantidad": 2, "observacion": "Poco picante"}]},
            format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()),
        )

    def test_pedido_confirmado_genera_comanda_con_items_congelados(self):
        response = self._create_order()
        self.assertEqual(response.status_code, 201, response.data)
        pedido = Pedido.objects.get(pk=response.data["id"])
        comanda = Comanda.objects.get(pedido=pedido, estacion=self.cocina_station)
        self.assertEqual(comanda.estado, EstadoComanda.PENDIENTE)
        item = ComandaItem.objects.get(comanda=comanda)
        self.assertEqual((item.nombre_producto, item.cantidad, item.observacion), ("Sopa", 2, "Poco picante"))

    def test_cocina_y_barra_solo_consultan_su_estacion(self):
        self._create_order()
        self.client.force_authenticate(self.cocina)
        self.assertEqual(len(self.client.get("/api/comandas/").data), 1)
        self.client.force_authenticate(self.barra)
        self.assertEqual(len(self.client.get("/api/comandas/").data), 0)

    def test_pedido_separa_comandas_por_estacion_y_deriva_listo_parcial(self):
        bebida = Producto.objects.create(
            categoria=self.categoria, nombre="Jugo", precio=Decimal("6.00"),
            modalidad_preparacion=ModalidadPreparacion.POR_ESTACION,
        )
        bebida.estaciones.add(self.barra_station)
        self.client.force_authenticate(self.mozo)
        order = self.client.post(
            "/api/pedidos/",
            {"atencion": self.atencion.pk, "lineas": [
                {"producto": self.plato.pk, "cantidad": 1}, {"producto": bebida.pk, "cantidad": 2},
            ]}, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()),
        )
        self.assertEqual(order.status_code, 201, order.data)
        comanda_cocina = Comanda.objects.get(pedido_id=order.data["id"], estacion=self.cocina_station)
        comanda_barra = Comanda.objects.get(pedido_id=order.data["id"], estacion=self.barra_station)
        self.assertEqual(comanda_cocina.items.get().nombre_producto, "Sopa")
        self.assertEqual(comanda_barra.items.get().nombre_producto, "Jugo")
        self.client.force_authenticate(self.cocina)
        self.client.post(f"/api/comandas/{comanda_cocina.pk}/avanzar/", {"estado": "EN_PREPARACION"}, format="json")
        self.client.post(f"/api/comandas/{comanda_cocina.pk}/avanzar/", {"estado": "LISTA"}, format="json")
        self.assertEqual(Pedido.objects.get(pk=order.data["id"]).estado, EstadoPedido.PARCIALMENTE_LISTO)

    def test_transiciones_de_preparacion_actualizan_pedido_y_entrega(self):
        order = self._create_order()
        comanda = Comanda.objects.get(pedido_id=order.data["id"])
        self.client.force_authenticate(self.cocina)
        preparing = self.client.post(
            f"/api/comandas/{comanda.pk}/avanzar/", {"estado": "EN_PREPARACION"}, format="json"
        )
        self.assertEqual(preparing.status_code, 200, preparing.data)
        self.assertEqual(Pedido.objects.get(pk=order.data["id"]).estado, EstadoPedido.EN_PREPARACION)
        ready = self.client.post(f"/api/comandas/{comanda.pk}/avanzar/", {"estado": "LISTA"}, format="json")
        self.assertEqual(ready.status_code, 200, ready.data)
        self.assertEqual(Pedido.objects.get(pk=order.data["id"]).estado, EstadoPedido.LISTO)
        self.client.force_authenticate(self.mozo)
        delivered = self.client.post(f"/api/comandas/{comanda.pk}/entregar/", {}, format="json")
        self.assertEqual(delivered.status_code, 200, delivered.data)
        pedido = Pedido.objects.get(pk=order.data["id"])
        self.assertEqual(pedido.estado, EstadoPedido.ENTREGADO)
        self.assertIsNotNone(pedido.entregado_en)

    def test_cancela_pedido_y_comandas_pendientes_conservando_historial(self):
        order = self._create_order()
        comanda = Comanda.objects.get(pedido_id=order.data["id"])
        self.client.force_authenticate(self.mozo)
        response = self.client.post(
            f"/api/pedidos/{order.data['id']}/anular/", {"motivo": "Error de registro"}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(Pedido.objects.get(pk=order.data["id"]).estado, EstadoPedido.ANULADO)
        self.assertEqual(Comanda.objects.get(pk=comanda.pk).estado, EstadoComanda.ANULADA)
        self.assertEqual(ComandaItem.objects.filter(comanda=comanda).count(), 1)

    def test_pedido_no_se_anula_si_la_comanda_ya_esta_en_preparacion(self):
        order = self._create_order()
        comanda = Comanda.objects.get(pedido_id=order.data["id"])
        comanda.estado = EstadoComanda.EN_PREPARACION
        comanda.save(update_fields=("estado",))
        self.client.force_authenticate(self.mozo)
        response = self.client.post(
            f"/api/pedidos/{order.data['id']}/anular/", {"motivo": "No proceder"}, format="json"
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(Pedido.objects.get(pk=order.data["id"]).estado, EstadoPedido.CONFIRMADO)

    def test_otro_mozo_no_puede_entregar_una_comanda_ajena(self):
        order = self._create_order()
        comanda = Comanda.objects.get(pedido_id=order.data["id"])
        comanda.estado = EstadoComanda.LISTA
        comanda.save(update_fields=("estado",))
        self.client.force_authenticate(self.other_mozo)
        response = self.client.post(f"/api/comandas/{comanda.pk}/entregar/", {}, format="json")
        self.assertIn(response.status_code, (403, 404))

    def test_no_elimina_comandas_fisicamente(self):
        order = self._create_order()
        with self.assertRaises(PermissionDenied):
            Comanda.objects.filter(pedido_id=order.data["id"]).delete()


@override_settings(CHANNEL_LAYERS={"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}})
class ComandaWebSocketTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(username="ws-admin")
        self.mozo = User.objects.create_user(username="ws-mozo")
        role, _ = Rol.objects.get_or_create(codigo=CodigoRol.MOZO)
        role.permisos.add(*Permission.objects.filter(content_type__app_label="comandas", codename="view_comanda"))
        UsuarioRol.asignar(actor=self.admin, usuario=self.mozo, rol=role)

    @staticmethod
    async def _communicate(protocols, event=None):
        app = JWTSubprotocolAuthMiddleware(URLRouter(websocket_urlpatterns))
        communicator = ApplicationCommunicator(app, {
            "type": "websocket", "asgi": {"version": "3.0"},
            "path": "/ws/comandas/", "raw_path": b"/ws/comandas/",
            "headers": [], "query_string": b"", "subprotocols": protocols,
            "client": ("127.0.0.1", 10000), "server": ("127.0.0.1", 8000),
        })
        await communicator.send_input({"type": "websocket.connect"})
        accepted = await communicator.receive_output(timeout=2)
        if accepted["type"] == "websocket.accept" and event:
            await event()
            message = await communicator.receive_output(timeout=2)
            await communicator.send_input({"type": "websocket.disconnect", "code": 1000})
            await communicator.wait()
            return accepted, message
        await communicator.wait()
        return accepted, None

    def test_jwt_conecta_y_recibe_eventos_de_estacion_autorizada(self):
        token = str(AccessToken.for_user(self.mozo))

        async def send_event():
            await get_channel_layer().group_send("comandas.mozo.{}".format(self.mozo.pk), {
                "type": "comanda.evento", "data": {"comanda_id": 7, "estado": "LISTA"},
            })

        accepted, message = async_to_sync(self._communicate)(
            ["capricho.v1", f"bearer.{token}"], send_event,
        )
        self.assertEqual(accepted["type"], "websocket.accept")
        self.assertEqual(accepted["subprotocol"], "capricho.v1")
        self.assertEqual(message["text"], '{"comanda_id": 7, "estado": "LISTA"}')

    def test_websocket_sin_jwt_es_rechazado(self):
        closed, _ = async_to_sync(self._communicate)(["capricho.v1"])
        self.assertEqual(closed["type"], "websocket.close")
        self.assertEqual(closed["code"], 4401)
