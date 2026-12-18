import uuid
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from rest_framework.test import APIClient

from catalogo.models import Categoria, Producto
from operacion.models import Atencion, EstadoAtencion, EstadoMesa, Mesa
from pedidos.models import EstadoPedido, LineaPedido, Pedido
from usuarios.models import CodigoRol, Rol, UsuarioRol

from .models import Caja, EstadoCaja, EstadoPago, Pago


class CajaAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(username="caja-admin")
        self.cajero = User.objects.create_user(username="caja-operador")
        self.role, _ = Rol.objects.get_or_create(codigo=CodigoRol.CAJERO)
        self.role.permisos.add(*Permission.objects.filter(
            content_type__app_label="caja",
            codename__in=("view_caja", "add_caja", "manage_caja", "view_pago", "add_pago", "cancel_pago"),
        ))
        UsuarioRol.asignar(actor=self.admin, usuario=self.cajero, rol=self.role)
        self.client = APIClient()
        self.client.force_authenticate(self.cajero)
        self.category = Categoria.objects.create(nombre="Caja test")
        self.product = Producto.objects.create(categoria=self.category, nombre="Consumo", precio=Decimal("25.00"))
        self.mozo = User.objects.create_user(username="caja-mozo")
        self.table = Mesa.objects.create(numero=901, capacidad=4, estado=EstadoMesa.OCUPADA, mozo_asignado=self.mozo)
        self.attention = Atencion.objects.create(mesa=self.table, mozo=self.mozo, iniciada_por=self.mozo)
        self.order = Pedido.objects.create(
            atencion=self.attention, creado_por=self.mozo, estado=EstadoPedido.ENTREGADO,
            clave_idempotencia=uuid.uuid4(), huella_solicitud="test-caja",
        )
        LineaPedido.objects.create(
            pedido=self.order, producto=self.product, nombre_producto=self.product.nombre,
            cantidad=1, precio_unitario=Decimal("25.00"),
        )
        opened = self.client.post("/api/caja/cajas/abrir/", {"monto_apertura": "100.00"}, format="json")
        self.assertEqual(opened.status_code, 201, opened.data)
        self.caja = Caja.objects.get(pk=opened.data["id"])

    def test_apertura_unica_y_pago_idempotente_con_saldo_servidor(self):
        second_open = self.client.post("/api/caja/cajas/abrir/", {"monto_apertura": "0.00"}, format="json")
        self.assertEqual(second_open.status_code, 409)
        key = uuid.uuid4()
        payload = {"atencion": self.attention.pk, "monto": "10.00", "metodo": "EFECTIVO"}
        first = self.client.post("/api/caja/pagos/", payload, format="json", HTTP_IDEMPOTENCY_KEY=str(key))
        retry = self.client.post("/api/caja/pagos/", payload, format="json", HTTP_IDEMPOTENCY_KEY=str(key))
        self.assertEqual(first.status_code, 201, first.data)
        self.assertEqual(retry.status_code, 200, retry.data)
        self.assertEqual(Pago.objects.count(), 1)
        self.assertEqual(first.data["saldo_pendiente"], "15.00")
        self.attention.refresh_from_db()
        self.assertEqual(self.attention.estado, EstadoAtencion.PENDIENTE_PAGO)

    def test_no_sobrepaga_y_cierra_atencion_solo_con_saldo_cero(self):
        too_much = self.client.post("/api/caja/pagos/", {
            "atencion": self.attention.pk, "monto": "30.00", "metodo": "TARJETA",
        }, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
        self.assertEqual(too_much.status_code, 400)
        paid = self.client.post("/api/caja/pagos/", {
            "atencion": self.attention.pk, "monto": "25.00", "metodo": "TARJETA",
        }, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
        self.assertEqual(paid.status_code, 201, paid.data)
        closed = self.client.post("/api/caja/pagos/cerrar-atencion/", {
            "atencion_id": self.attention.pk,
        }, format="json")
        self.assertEqual(closed.status_code, 200, closed.data)
        self.attention.refresh_from_db()
        self.table.refresh_from_db()
        self.assertEqual(self.attention.estado, EstadoAtencion.CERRADA)
        self.assertEqual(self.table.estado, EstadoMesa.LIMPIEZA)

    def test_anulacion_conserva_pago_y_reabre_saldo(self):
        paid = self.client.post("/api/caja/pagos/", {
            "atencion": self.attention.pk, "monto": "25.00", "metodo": "EFECTIVO",
        }, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
        pago_id = paid.data["pago"]["id"]
        cancelled = self.client.post(f"/api/caja/pagos/{pago_id}/anular/", {
            "motivo": "Corrección autorizada",
        }, format="json")
        self.assertEqual(cancelled.status_code, 200, cancelled.data)
        self.assertEqual(cancelled.data["saldo_pendiente"], "25.00")
        self.assertEqual(Pago.objects.get(pk=pago_id).estado, EstadoPago.ANULADO)
        self.assertEqual(Pago.objects.count(), 1)

    def test_cierre_de_caja_registra_monto_esperado_y_diferencia(self):
        paid = self.client.post("/api/caja/pagos/", {
            "atencion": self.attention.pk, "monto": "10.00", "metodo": "EFECTIVO",
        }, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
        self.assertEqual(paid.status_code, 201)
        closed = self.client.post(f"/api/caja/cajas/{self.caja.pk}/cerrar/", {
            "monto_declarado": "110.00",
        }, format="json")
        self.assertEqual(closed.status_code, 200, closed.data)
        self.assertEqual(closed.data["monto_cierre_esperado"], "110.00")
        self.assertEqual(closed.data["diferencia_cierre"], Decimal("0.00"))
        self.assertEqual(Caja.objects.get(pk=self.caja.pk).estado, EstadoCaja.CERRADA)

    def test_caja_y_pagos_bloquean_eliminacion_fisica(self):
        from django.core.exceptions import PermissionDenied

        pago = Pago.objects.create(
            caja=self.caja, atencion=self.attention, monto=Decimal("1.00"), metodo="EFECTIVO",
            registrado_por=self.cajero,
        )
        with self.assertRaises(PermissionDenied):
            self.caja.delete()
        with self.assertRaises(PermissionDenied):
            Caja.objects.filter(pk=self.caja.pk).delete()
        with self.assertRaises(PermissionDenied):
            pago.delete()
        with self.assertRaises(PermissionDenied):
            Pago.objects.filter(pk=pago.pk).delete()
