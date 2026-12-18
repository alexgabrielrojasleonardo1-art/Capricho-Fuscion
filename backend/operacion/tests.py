from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied
from django.test import TestCase
from rest_framework.test import APIClient

from auditoria.models import EventoAuditoria
from usuarios.models import CodigoRol, Rol, UsuarioRol

from .models import Atencion, EstadoAtencion, EstadoMesa, Mesa
from .services import ConflictError, cerrar_atencion_con_saldo_cero, cambiar_estado_mesa


class OperacionAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user_number = 0
        User = get_user_model()
        self.technical_admin = User.objects.create_superuser(username="operacion-test-admin")
        self.supervisor = self.user_with_role(
            CodigoRol.SUPERVISOR,
            "view_mesa", "add_mesa", "change_mesa", "change_mesa_state",
            "view_atencion",
        )
        self.mozo = self.user_with_role(
            CodigoRol.MOZO,
            "view_mesa", "view_atencion", "start_assigned_attention",
        )

    def user_with_role(self, code, *codenames):
        role, _ = Rol.objects.get_or_create(codigo=code)
        permissions = Permission.objects.filter(
            content_type__app_label="operacion", codename__in=codenames
        )
        role.permisos.set(permissions)
        self.user_number += 1
        user = get_user_model().objects.create_user(username=f"operacion-{code}-{self.user_number}")
        UsuarioRol.asignar(actor=self.technical_admin, usuario=user, rol=role)
        return user

    def api_as(self, user):
        self.client.force_authenticate(user)

    def create_table(self, number=1):
        self.api_as(self.supervisor)
        response = self.client.post("/api/operacion/mesas/", {"numero": number, "capacidad": 4}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        return response.data["id"]

    def assign_waiter(self, mesa_id, mozo=None):
        self.api_as(self.supervisor)
        response = self.client.post(
            f"/api/operacion/mesas/{mesa_id}/asignar-mozo/",
            {"mozo_id": (mozo or self.mozo).pk},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)

    def test_supervisor_crea_consulta_y_configura_mesa(self):
        mesa_id = self.create_table()
        self.api_as(self.supervisor)
        response = self.client.get("/api/operacion/mesas/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]["estado"], EstadoMesa.DISPONIBLE)
        response = self.client.patch(
            f"/api/operacion/mesas/{mesa_id}/", {"capacidad": 6}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Mesa.objects.get(pk=mesa_id).capacidad, 6)

    def test_mozo_solo_consulta_sus_mesas_e_inicia_su_atencion(self):
        mesa_id = self.create_table()
        other_mesa_id = self.create_table(number=2)
        self.assign_waiter(mesa_id)
        self.api_as(self.supervisor)
        self.assign_waiter(other_mesa_id, self.user_with_role(
            CodigoRol.MOZO, "view_mesa", "view_atencion", "start_assigned_attention"
        ))

        self.api_as(self.mozo)
        listing = self.client.get("/api/operacion/mesas/")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual([item["id"] for item in listing.data], [mesa_id])
        response = self.client.post(f"/api/operacion/mesas/{mesa_id}/iniciar-atencion/", {}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["estado"], EstadoAtencion.ABIERTA)
        self.assertEqual(response.data["mozo"], self.mozo.pk)
        self.assertEqual(Mesa.objects.get(pk=mesa_id).estado, EstadoMesa.OCUPADA)
        self.assertEqual(self.client.get("/api/operacion/atenciones/").data[0]["id"], response.data["id"])
        self.assertEqual(
            self.client.post(f"/api/operacion/mesas/{other_mesa_id}/iniciar-atencion/", {}, format="json").status_code,
            403,
        )

    def test_cajero_no_puede_acceder_a_operacion(self):
        cashier = self.user_with_role(CodigoRol.CAJERO, "view_mesa", "change_mesa")
        self.api_as(cashier)
        self.assertEqual(self.client.get("/api/operacion/mesas/").status_code, 403)
        mesa = Mesa.objects.create(numero=99, capacidad=2)
        self.assertEqual(
            self.client.patch(f"/api/operacion/mesas/{mesa.pk}/", {"capacidad": 3}, format="json").status_code,
            403,
        )

    def test_propietario_y_gerente_operan_sin_ser_superusuarios(self):
        for code in (CodigoRol.PROPIETARIO, CodigoRol.GERENTE):
            with self.subTest(role=code):
                actor = self.user_with_role(
                    code, "view_mesa", "add_mesa", "change_mesa", "change_mesa_state",
                    "view_atencion", "add_atencion", "start_assigned_attention", "cancel_attention",
                )
                self.assertFalse(actor.is_superuser)
                self.api_as(actor)
                response = self.client.post(
                    "/api/operacion/mesas/", {"numero": 100 + self.user_number, "capacidad": 2}, format="json"
                )
                self.assertEqual(response.status_code, 201, response.data)

    def test_contador_y_auditor_consultan_sin_poder_modificar(self):
        mesa_id = self.create_table()
        self.assign_waiter(mesa_id)
        for code in (CodigoRol.CONTADOR, CodigoRol.AUDITOR):
            with self.subTest(role=code):
                actor = self.user_with_role(
                    code, "view_mesa", "view_atencion", "change_mesa", "change_mesa_state"
                )
                self.api_as(actor)
                self.assertEqual(self.client.get("/api/operacion/mesas/").status_code, 200)
                response = self.client.patch(
                    f"/api/operacion/mesas/{mesa_id}/", {"capacidad": 10}, format="json"
                )
                self.assertEqual(response.status_code, 403)

    def test_no_se_puede_borrar_mesa_por_api_ni_queryset(self):
        mesa_id = self.create_table()
        self.api_as(self.supervisor)
        self.assertEqual(self.client.delete(f"/api/operacion/mesas/{mesa_id}/").status_code, 403)
        with self.assertRaises(PermissionDenied):
            Mesa.objects.filter(pk=mesa_id).delete()

    def test_transiciones_de_mesa_se_validan_y_quedan_auditadas(self):
        mesa_id = self.create_table()
        self.api_as(self.supervisor)
        response = self.client.post(
            f"/api/operacion/mesas/{mesa_id}/transicionar/", {"estado": "RESERVADA"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        response = self.client.post(
            f"/api/operacion/mesas/{mesa_id}/transicionar/", {"estado": "OCUPADA"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        mesa = Mesa.objects.get(pk=mesa_id)
        self.assertEqual(mesa.estado, EstadoMesa.RESERVADA)
        self.assertTrue(EventoAuditoria.objects.filter(entidad="operacion.Mesa", accion="cambiar_estado").exists())

    def test_dos_intentos_de_inicio_no_crean_atenciones_duplicadas(self):
        mesa_id = self.create_table()
        self.assign_waiter(mesa_id)
        self.api_as(self.mozo)
        first = self.client.post(f"/api/operacion/mesas/{mesa_id}/iniciar-atencion/", {}, format="json")
        second = self.client.post(f"/api/operacion/mesas/{mesa_id}/iniciar-atencion/", {}, format="json")
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 409)
        self.assertEqual(Atencion.objects.filter(mesa_id=mesa_id).count(), 1)

    def test_cerrar_atencion_requiere_saldo_cero_y_pasa_a_limpieza(self):
        mesa_id = self.create_table()
        self.assign_waiter(mesa_id)
        self.api_as(self.mozo)
        response = self.client.post(f"/api/operacion/mesas/{mesa_id}/iniciar-atencion/", {}, format="json")
        atencion_id = response.data["id"]
        with self.assertRaises(ConflictError):
            cerrar_atencion_con_saldo_cero(atencion_id=atencion_id, saldo_pendiente=Decimal("1.00"), actor=self.supervisor)
        atencion = cerrar_atencion_con_saldo_cero(
            atencion_id=atencion_id, saldo_pendiente=Decimal("0.00"), actor=self.supervisor
        )
        self.assertEqual(atencion.estado, EstadoAtencion.CERRADA)
        self.assertEqual(Mesa.objects.get(pk=mesa_id).estado, EstadoMesa.LIMPIEZA)

    def test_anulacion_conserva_atencion_y_mesa(self):
        mesa_id = self.create_table()
        self.assign_waiter(mesa_id)
        self.api_as(self.mozo)
        response = self.client.post(f"/api/operacion/mesas/{mesa_id}/iniciar-atencion/", {}, format="json")
        atencion_id = response.data["id"]
        owner = self.user_with_role(CodigoRol.PROPIETARIO, "view_atencion", "cancel_attention")
        self.api_as(owner)
        response = self.client.post(f"/api/operacion/atenciones/{atencion_id}/anular/", {}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(Atencion.objects.get(pk=atencion_id).estado, EstadoAtencion.ANULADA)
        self.assertEqual(Mesa.objects.get(pk=mesa_id).estado, EstadoMesa.LIMPIEZA)


class OperacionAuditTests(TestCase):
    def test_eventos_son_inmutables(self):
        event = EventoAuditoria.objects.create(
            entidad="operacion.Mesa", objeto_id="1", accion="test", despues={"estado": "DISPONIBLE"}
        )
        with self.assertRaises(PermissionDenied):
            event.delete()
        with self.assertRaises(PermissionDenied):
            EventoAuditoria.objects.filter(pk=event.pk).update(accion="editado")
        with self.assertRaises(PermissionDenied):
            EventoAuditoria.objects.filter(pk=event.pk).delete()
