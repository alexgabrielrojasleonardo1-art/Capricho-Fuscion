import uuid
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied
from django.test import TestCase
from rest_framework.test import APIClient

from auditoria.models import EventoAuditoria
from catalogo.models import Categoria, EstacionPreparacion, ModalidadPreparacion, Producto
from operacion.models import Atencion, EstadoAtencion, EstadoMesa, Mesa
from usuarios.models import CodigoRol, Rol, UsuarioRol

from .models import EstadoPedido, LineaPedido, Pedido


class PedidoAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(username="pedidos-admin")
        self.mozo = User.objects.create_user(username="pedidos-mozo")
        self.cajero = User.objects.create_user(username="pedidos-cajero")
        self.contador = User.objects.create_user(username="pedidos-contador")
        self.auditor = User.objects.create_user(username="pedidos-auditor")
        self.cliente = APIClient()

        self._role(self.mozo, CodigoRol.MOZO, "view_pedido", "add_pedido", "change_pedido", "cancel_pedido", "deliver_pedido", "approve_qr_pedido")
        Rol.objects.get(codigo=CodigoRol.MOZO).permisos.add(*Permission.objects.filter(
            content_type__app_label="comandas", codename__in=("view_comanda", "deliver_comanda")
        ))
        self._role(self.cajero, CodigoRol.CAJERO, "view_pedido", "add_pedido", "change_pedido", "cancel_pedido")

        self.mesa = Mesa.objects.create(numero=801, capacidad=4, estado=EstadoMesa.OCUPADA, mozo_asignado=self.mozo)
        self.atencion = Atencion.objects.create(
            mesa=self.mesa, mozo=self.mozo, iniciada_por=self.mozo, estado=EstadoAtencion.ABIERTA,
        )
        self.categoria = Categoria.objects.create(nombre="Pedidos API")
        self.producto = Producto.objects.create(
            categoria=self.categoria, nombre="Agua", precio=Decimal("4.50"),
            modalidad_preparacion=ModalidadPreparacion.SIN_PREPARACION,
        )

    def _role(self, user, code, *codenames):
        role, _ = Rol.objects.get_or_create(codigo=code)
        permissions = Permission.objects.filter(content_type__app_label="pedidos", codename__in=codenames)
        role.permisos.add(*permissions)
        UsuarioRol.asignar(actor=self.admin, usuario=user, rol=role)

    def _payload(self, cantidad=2):
        return {
            "atencion": self.atencion.pk,
            "observacion": "Sin hielo",
            "lineas": [{"producto": self.producto.pk, "cantidad": cantidad, "observacion": "Fría"}],
        }

    def _post(self, user, payload=None, key=None):
        self.cliente.force_authenticate(user)
        return self.cliente.post(
            "/api/pedidos/", payload or self._payload(), format="json",
            HTTP_IDEMPOTENCY_KEY=str(key or uuid.uuid4()),
        )

    def test_crea_pedido_con_precio_del_servidor_y_reintento_idempotente(self):
        key = uuid.uuid4()
        payload = self._payload()
        payload["lineas"][0]["precio_unitario"] = "0.01"
        first = self._post(self.mozo, payload, key)
        second = self._post(self.mozo, payload, key)
        self.assertEqual(first.status_code, 201, first.data)
        self.assertEqual(second.status_code, 200, second.data)
        self.assertEqual(Pedido.objects.count(), 1)
        line = LineaPedido.objects.get()
        self.assertEqual(line.precio_unitario, Decimal("4.50"))
        self.assertEqual(first.data["total"], "9.00")

    def test_reutilizar_clave_con_payload_distinto_da_conflicto(self):
        key = uuid.uuid4()
        self.assertEqual(self._post(self.mozo, key=key).status_code, 201)
        response = self._post(self.mozo, self._payload(cantidad=3), key)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(Pedido.objects.count(), 1)

    def test_no_crea_pedido_si_producto_no_disponible_o_sin_ruta(self):
        self.producto.disponible = False
        self.producto.save(update_fields=("disponible",))
        response = self._post(self.mozo)
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Pedido.objects.exists())

    def test_admite_una_estacion_y_bloquea_asignacion_multiple_sin_regla_de_reparto(self):
        cocina = EstacionPreparacion.objects.get(codigo="COCINA")
        barra = EstacionPreparacion.objects.get(codigo="BARRA")
        self.producto.modalidad_preparacion = ModalidadPreparacion.POR_ESTACION
        self.producto.save(update_fields=("modalidad_preparacion",))
        self.producto.estaciones.set([cocina])
        allowed = self._post(self.mozo)
        self.assertEqual(allowed.status_code, 201, allowed.data)

        self.producto.estaciones.set([cocina, barra])
        blocked = self._post(self.mozo)
        self.assertEqual(blocked.status_code, 400)
        self.assertEqual(Pedido.objects.count(), 1)

    def test_modificar_conserva_snapshot_historico_y_actualiza_linea_vigente(self):
        created = self._post(self.mozo)
        pedido_id = created.data["id"]
        self.producto.precio = Decimal("5.00")
        self.producto.save(update_fields=("precio",))
        self.cliente.force_authenticate(self.mozo)
        response = self.cliente.patch(
            f"/api/pedidos/{pedido_id}/",
            {"lineas": [{"producto": self.producto.pk, "cantidad": 1}]}, format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(LineaPedido.objects.filter(pedido_id=pedido_id).count(), 2)
        self.assertEqual(LineaPedido.objects.filter(pedido_id=pedido_id, vigente=False).get().precio_unitario,
                         Decimal("4.50"))
        self.assertEqual(response.data["total"], "5.00")

    def test_solo_modifica_pedido_confirmado_y_sin_comandas(self):
        response = self._post(self.mozo)
        pedido = Pedido.objects.get(pk=response.data["id"])
        pedido.estado = EstadoPedido.EN_PREPARACION
        pedido.save(update_fields=("estado",))
        self.cliente.force_authenticate(self.mozo)
        blocked = self.cliente.patch(
            f"/api/pedidos/{pedido.pk}/", {"observacion": "cambio"}, format="json"
        )
        self.assertEqual(blocked.status_code, 409)

    def test_anulacion_conserva_pedido_lineas_y_auditoria(self):
        response = self._post(self.mozo)
        pedido_id = response.data["id"]
        self.cliente.force_authenticate(self.mozo)
        cancelled = self.cliente.post(
            f"/api/pedidos/{pedido_id}/anular/", {"motivo": "Cliente desistió"}, format="json"
        )
        self.assertEqual(cancelled.status_code, 200, cancelled.data)
        self.assertEqual(Pedido.objects.get(pk=pedido_id).estado, EstadoPedido.ANULADO)
        self.assertEqual(LineaPedido.objects.filter(pedido_id=pedido_id).count(), 1)
        self.assertTrue(EventoAuditoria.objects.filter(entidad="pedidos.Pedido", accion="anular").exists())

    def test_pedido_sin_preparacion_puede_entregarse_directamente(self):
        created = self._post(self.mozo)
        pedido = Pedido.objects.get(pk=created.data["id"])
        self.assertEqual(pedido.estado, EstadoPedido.LISTO)
        self.cliente.force_authenticate(self.mozo)
        response = self.cliente.post(f"/api/pedidos/{pedido.pk}/entregar/", {}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        pedido.refresh_from_db()
        self.assertEqual(pedido.estado, EstadoPedido.ENTREGADO)
        self.assertIsNotNone(pedido.entregado_en)

    def test_cajero_contador_y_auditor_no_pueden_crear_pedido(self):
        for user in (self.cajero, self.contador, self.auditor):
            with self.subTest(user=user.username):
                result = self._post(user)
                self.assertEqual(result.status_code, 403)
        self.assertFalse(Pedido.objects.exists())

    def test_mozo_no_puede_operar_atencion_de_otro_mozo(self):
        User = get_user_model()
        otro = User.objects.create_user(username="otro-mozo-pedidos")
        self._role(otro, CodigoRol.MOZO, "view_pedido", "add_pedido", "change_pedido", "cancel_pedido", "deliver_pedido")
        other_mesa = Mesa.objects.create(numero=802, capacidad=2, mozo_asignado=otro)
        other_attention = Atencion.objects.create(mesa=other_mesa, mozo=otro, iniciada_por=otro)
        response = self._post(self.mozo, {
            "atencion": other_attention.pk,
            "lineas": [{"producto": self.producto.pk, "cantidad": 1}],
        })
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Pedido.objects.exists())

    def test_no_admite_eliminacion_fisica(self):
        response = self._post(self.mozo)
        pedido = Pedido.objects.get(pk=response.data["id"])
        with self.assertRaises(PermissionDenied):
            pedido.delete()

    def test_qr_muestra_carta_y_crea_solicitud_pendiente_idempotente(self):
        url = f"/api/qr/mesas/{self.mesa.qr_token}/"
        menu = self.cliente.get(url + "menu/")
        self.assertEqual(menu.status_code, 200)
        self.assertEqual(menu.data["mesa"]["numero"], self.mesa.numero)
        self.assertEqual(menu.data["categorias"][0]["productos"][0]["precio"], "4.50")

        key = uuid.uuid4()
        payload = {"lineas": [{"producto": self.producto.pk, "cantidad": 2}], "observacion": "Poca azúcar"}
        first = self.cliente.post(
            url + "pedidos/", payload, format="json", HTTP_IDEMPOTENCY_KEY=str(key)
        )
        retry = self.cliente.post(
            url + "pedidos/", payload, format="json", HTTP_IDEMPOTENCY_KEY=str(key)
        )
        self.assertEqual(first.status_code, 201, first.data)
        self.assertEqual(retry.status_code, 200, retry.data)
        pedido = Pedido.objects.get()
        self.assertEqual(pedido.estado, EstadoPedido.PENDIENTE_APROBACION)
        self.assertIsNone(pedido.creado_por)
        self.assertEqual(pedido.comandas.count(), 0)
        self.assertEqual(first.data["token_seguimiento"], str(pedido.token_seguimiento))
        tracking = self.cliente.get(f"/api/qr/seguimiento/{pedido.token_seguimiento}/")
        self.assertEqual(tracking.status_code, 200)
        self.assertEqual(tracking.data["estado"], EstadoPedido.PENDIENTE_APROBACION)

    def test_mozo_aprueba_solicitud_qr_y_solo_entonces_genera_comanda(self):
        cocina = EstacionPreparacion.objects.get(codigo="COCINA")
        preparado = Producto.objects.create(
            categoria=self.categoria, nombre="Sopa QR", precio=Decimal("8.00"),
            modalidad_preparacion=ModalidadPreparacion.POR_ESTACION,
        )
        preparado.estaciones.add(cocina)
        url = f"/api/qr/mesas/{self.mesa.qr_token}/pedidos/"
        created = self.cliente.post(
            url, {"lineas": [{"producto": preparado.pk, "cantidad": 1}]}, format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()),
        )
        self.assertEqual(created.status_code, 201, created.data)
        self.cliente.force_authenticate(self.mozo)
        approved = self.cliente.post(f"/api/pedidos/{created.data['id']}/aprobar/", {}, format="json")
        self.assertEqual(approved.status_code, 200, approved.data)
        pedido = Pedido.objects.get(pk=created.data["id"])
        self.assertEqual(pedido.estado, EstadoPedido.CONFIRMADO)
        self.assertEqual(pedido.comandas.count(), 1)
        self.assertEqual(pedido.comandas.get().estacion.codigo, "COCINA")


class PersonalizacionPedidosTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model
        from django.core.management import call_command

        Usuario = get_user_model()

        call_command("seed_roles")
        call_command("seed_role_permissions")
        self.client = APIClient()
        self.superuser = Usuario.objects.create_superuser("admin_pers", "ap@capricho.local", "AdminPass123!")
        self.mozo = Usuario.objects.create_user("mozo_pers", "mp@capricho.local", "MozoPass123!")
        UsuarioRol.asignar(actor=self.superuser, usuario=self.mozo, rol=Rol.objects.get(codigo=CodigoRol.MOZO))
        self.mesa = Mesa.objects.create(numero=901, capacidad=4, estado=EstadoMesa.OCUPADA, mozo_asignado=self.mozo)
        self.atencion = Atencion.objects.create(
            mesa=self.mesa, mozo=self.mozo, iniciada_por=self.mozo, estado=EstadoAtencion.ABIERTA,
        )
        self.cocina = EstacionPreparacion.objects.get_or_create(codigo="COCINA", defaults={"nombre": "Cocina"})[0]
        self.barra = EstacionPreparacion.objects.get_or_create(codigo="BARRA", defaults={"nombre": "Barra"})[0]
        self.cat = Categoria.objects.create(nombre="Hamburguesas y Bebidas")
        self.hamburguesa = Producto.objects.create(
            categoria=self.cat,
            nombre="Hamburguesa Clásica",
            descripcion="Carne a la parrilla",
            ingredientes="Carne, lechuga, tomate, queso",
            descripcion_interna="Cocinar 4 min por lado",
            precio="20.00",
            modalidad_preparacion=ModalidadPreparacion.POR_ESTACION,
        )
        self.hamburguesa.estaciones.set([self.cocina])
        self.bebida = Producto.objects.create(
            categoria=self.cat,
            nombre="Limonada",
            precio="8.00",
            modalidad_preparacion=ModalidadPreparacion.POR_ESTACION,
        )
        self.bebida.estaciones.set([self.barra])

        from catalogo.models import OpcionPersonalizacion, TipoOpcionPersonalizacion
        self.sin_lechuga = OpcionPersonalizacion.objects.create(producto=self.hamburguesa, nombre="Sin lechuga")
        self.sin_tomate = OpcionPersonalizacion.objects.create(producto=self.hamburguesa, nombre="Sin tomate")
        self.queso_extra = OpcionPersonalizacion.objects.create(
            producto=self.hamburguesa, nombre="Queso extra", tipo=TipoOpcionPersonalizacion.ADICIONAL, precio_adicional="3.50"
        )
        self.sin_hielo = OpcionPersonalizacion.objects.create(producto=self.bebida, nombre="Sin hielo")

    def test_dos_hamburguesas_con_personalizaciones_distintas_y_bebida_a_barra(self):
        self.client.force_authenticate(self.mozo)
        res = self.client.post("/api/pedidos/", {
            "atencion": self.atencion.pk,
            "lineas": [
                {"producto": self.hamburguesa.pk, "cantidad": 1, "opciones_ids": [self.sin_lechuga.pk], "observacion": "Salsas aparte"},
                {"producto": self.hamburguesa.pk, "cantidad": 1, "opciones_ids": [self.sin_tomate.pk, self.queso_extra.pk], "observacion": "Bien cocida"},
                {"producto": self.bebida.pk, "cantidad": 1, "opciones_ids": [self.sin_hielo.pk]},
            ],
        }, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["total"], "51.50")  # 20 + (20 + 3.50) + 8
        pedido = Pedido.objects.get(pk=res.data["id"])
        comanda_cocina = pedido.comandas.get(estacion=self.cocina)
        comanda_barra = pedido.comandas.get(estacion=self.barra)
        items_cocina = list(comanda_cocina.items.order_by("pk"))
        self.assertEqual(len(items_cocina), 2)
        self.assertEqual(items_cocina[0].modificaciones, ["Sin lechuga"])
        self.assertEqual(items_cocina[0].observacion, "Salsas aparte")
        self.assertEqual(sorted(items_cocina[1].modificaciones), ["Queso extra", "Sin tomate"])
        self.assertEqual(items_cocina[1].observacion, "Bien cocida")
        item_barra = comanda_barra.items.get()
        self.assertEqual(item_barra.modificaciones, ["Sin hielo"])

    def test_carta_qr_no_expone_descripcion_interna(self):
        res = APIClient().get(f"/api/qr/mesas/{self.mesa.qr_token}/menu/")
        self.assertEqual(res.status_code, 200)
        productos = res.data["categorias"][0]["productos"]
        hamb = next(p for p in productos if p["id"] == self.hamburguesa.pk)
        self.assertNotIn("descripcion_interna", hamb)
        self.assertIn("ingredientes", hamb)
        self.assertGreaterEqual(len(hamb["opciones"]), 1)
