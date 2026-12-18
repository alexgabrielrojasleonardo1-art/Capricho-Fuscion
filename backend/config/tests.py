from unittest.mock import patch

from django.db import OperationalError
from django.test import TestCase
from rest_framework.test import APIClient


class HealthCheckTests(TestCase):
    def test_health_check_confirma_la_conexion_a_postgresql(self):
        response = APIClient().get("/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    @patch("config.health.connection.ensure_connection", side_effect=OperationalError("private database detail"))
    def test_health_check_no_expone_detalles_de_base_de_datos(self, _ensure_connection):
        response = APIClient().get("/health/")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"status": "unavailable"})


class ReportesResumenAPITests(TestCase):
    def test_reportes_requiere_rol_autorizado_y_calcula_totales_reales(self):
        from django.core.management import call_command
        from django.utils import timezone
        from caja.services import abrir_caja, registrar_pago
        from catalogo.models import Categoria, ModalidadPreparacion, Producto
        from operacion.models import Atencion, EstadoMesa, Mesa
        from pedidos.services import crear_pedido
        from usuarios.models import CodigoRol, Rol, Usuario, UsuarioRol
        import uuid

        call_command("seed_roles")
        call_command("seed_role_permissions")
        su = Usuario.objects.create_superuser("su_rep", "su_rep@capricho.local", "Pass12345!")
        cajero = Usuario.objects.create_user("caj_rep", "caj_rep@capricho.local", "Pass12345!")
        mozo = Usuario.objects.create_user("moz_rep", "moz_rep@capricho.local", "Pass12345!")
        UsuarioRol.asignar(actor=su, usuario=cajero, rol=Rol.objects.get(codigo=CodigoRol.CAJERO))
        UsuarioRol.asignar(actor=su, usuario=mozo, rol=Rol.objects.get(codigo=CodigoRol.MOZO))

        mesa = Mesa.objects.create(numero=701, capacidad=4, estado=EstadoMesa.OCUPADA, mozo_asignado=mozo)
        atencion = Atencion.objects.create(mesa=mesa, mozo=mozo, iniciada_por=mozo)
        cat = Categoria.objects.create(nombre="Reportes Cat")
        prod = Producto.objects.create(
            categoria=cat, nombre="Lomo Saltado", precio="35.00",
            modalidad_preparacion=ModalidadPreparacion.SIN_PREPARACION,
        )
        crear_pedido(
            actor=mozo, atencion_id=atencion.pk,
            lineas=[{"producto": prod, "cantidad": 2, "observacion": ""}],
            clave_idempotencia=uuid.uuid4(),
        )
        abrir_caja(actor=cajero, monto_apertura="100.00")
        registrar_pago(
            actor=cajero, atencion_id=atencion.pk, monto="70.00",
            metodo="EFECTIVO", clave_idempotencia=uuid.uuid4(),
        )

        client = APIClient()
        client.force_authenticate(mozo)
        self.assertEqual(client.get("/api/reportes/resumen/").status_code, 403)

        client.force_authenticate(cajero)
        hoy = timezone.localdate().isoformat()
        res = client.get(f"/api/reportes/resumen/?desde={hoy}&hasta={hoy}")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["total_recaudado"], "70.00")
        self.assertEqual(res.data["cantidad_pagos"], 1)
        self.assertEqual(res.data["top_productos"][0]["nombre_producto"], "Lomo Saltado")

        bad = client.get("/api/reportes/resumen/?desde=fecha-invalida")
        self.assertEqual(bad.status_code, 400)
