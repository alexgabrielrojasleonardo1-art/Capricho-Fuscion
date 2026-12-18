"""Pruebas unitarias que no crean ni migran una base de datos."""

from unittest.mock import Mock, patch
from types import SimpleNamespace

from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.core.management.base import CommandError
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIRequestFactory
from rest_framework.test import APIClient

from django.contrib.auth.backends import ModelBackend

from .backends import RoleModelBackend
from .management.commands.assign_role_permissions import Command
from .management.commands.seed_role_permissions import Command as SeedRolePermissionsCommand
from .models import CodigoRol, Rol, Usuario, UsuarioRol
from .permissions import RoleModelPermissions


class UsuarioModelTests(SimpleTestCase):
    def test_usuario_conserva_campos_estandar_de_django(self):
        for field_name in (
            "username",
            "email",
            "first_name",
            "last_name",
            "is_active",
            "is_staff",
            "is_superuser",
            "groups",
            "user_permissions",
        ):
            with self.subTest(field=field_name):
                Usuario._meta.get_field(field_name)

        self.assertEqual(Usuario._meta.label, "usuarios.Usuario")

    def test_usuario_se_desactiva_y_no_se_elimina_fisicamente(self):
        with self.assertRaises(PermissionDenied):
            Usuario(username="trabajador").delete()
        with self.assertRaises(PermissionDenied):
            Usuario.objects.all().delete()


class RolModelTests(SimpleTestCase):
    def test_incluye_los_roles_iniciales_acordados(self):
        self.assertEqual(
            {label for _codigo, label in CodigoRol.choices},
            {
                "Propietario", "Gerente", "Supervisor", "Cajero", "Almacenero",
                "Compras", "Contador", "Auditor", "Mozo", "Cocina", "Barra",
            },
        )

    def test_rol_usa_permisos_django(self):
        self.assertEqual(Rol._meta.get_field("permisos").remote_field.model._meta.label, "auth.Permission")

    def test_solo_lectura_gana_a_otros_roles_para_contador_y_auditor(self):
        roles = {CodigoRol.CAJERO, CodigoRol.CONTADOR}
        self.assertTrue(Usuario.permiso_bloqueado_por_rol("caja.change_cierre", roles))
        self.assertTrue(Usuario.permiso_bloqueado_por_rol("pedidos.add_pedido", roles))
        self.assertFalse(Usuario.permiso_bloqueado_por_rol("caja.view_cierre", roles))
        self.assertFalse(Usuario.permiso_bloqueado_por_rol(
            "catalogo.change_producto", {CodigoRol.CAJERO}
        ))

    def test_has_perm_no_permita_escritura_auditor_aunque_tenga_otro_rol(self):
        user = Usuario(username="trabajador", is_active=True, is_superuser=False)
        user.pk = 12
        role_manager = Mock()
        role_manager.filter.return_value.values_list.return_value = ["auditor", "cajero"]
        with patch.object(Usuario, "roles_asignados", role_manager):
            with patch("django.contrib.auth.models.PermissionsMixin.has_perm", return_value=True):
                self.assertFalse(user.has_perm("caja.change_cierre"))
                self.assertTrue(user.has_perm("caja.view_cierre"))

    def test_backend_django_combina_permisos_directos_y_de_rol(self):
        user = Mock(pk=12)
        user.get_role_permissions.return_value = {"pedidos.view_pedido"}
        backend = RoleModelBackend()
        with patch.object(ModelBackend, "get_user_permissions", return_value={"caja.view_cierre"}):
            permisos = backend.get_user_permissions(user)
        self.assertEqual(permisos, {"caja.view_cierre", "pedidos.view_pedido"})


class UsuarioRolAuthorizationTests(SimpleTestCase):
    def setUp(self):
        self.actor = Mock(is_authenticated=True, is_superuser=False, pk=1)
        self.actor.has_perm.return_value = True
        self.actor.get_all_permissions.return_value = {"catalogo.view_producto"}
        self.usuario = Mock(pk=2)
        self.rol = Mock()
        self.rol.permisos.values_list.return_value = [("catalogo", "view_producto")]

    def test_asignador_con_permiso_puede_otorgar_permisos_que_posee(self):
        UsuarioRol._validar_actor(self.actor, self.usuario, self.rol)

    def test_usuario_no_puede_asignarse_un_rol(self):
        self.usuario.pk = self.actor.pk
        with self.assertRaises(PermissionDenied):
            UsuarioRol._validar_actor(self.actor, self.usuario, self.rol)

    def test_no_puede_otorgar_permisos_que_no_posee(self):
        self.rol.permisos.values_list.return_value = [("caja", "delete_cierre")]
        self.actor.has_perm.side_effect = lambda permission: permission == "usuarios.assign_user_roles"
        with self.assertRaises(PermissionDenied):
            UsuarioRol._validar_actor(self.actor, self.usuario, self.rol)

    def test_asignador_sin_permiso_no_puede_asignar_roles(self):
        self.actor.has_perm.return_value = False
        with self.assertRaises(PermissionDenied):
            UsuarioRol._validar_actor(self.actor, self.usuario, self.rol)

    def test_superusuario_puede_asignar_sin_escalar_por_rol(self):
        self.actor.is_superuser = True
        self.rol.permisos.values_list.side_effect = AssertionError("No debe consultar permisos del rol")
        UsuarioRol._validar_actor(self.actor, self.usuario, self.rol)

    def test_asignacion_nueva_exige_rastro_de_autorizacion(self):
        asignacion = UsuarioRol(usuario_id=2, rol_id=1)
        with self.assertRaises(PermissionDenied):
            asignacion.save()


class RolePermissionPolicyTests(SimpleTestCase):
    @staticmethod
    def permission(app_label, codename):
        return SimpleNamespace(content_type=SimpleNamespace(app_label=app_label), codename=codename)

    def test_propietario_puede_recibir_permisos_funcionales_sin_superusuario(self):
        Command.validate_permission("propietario", self.permission("caja", "change_cierre"))
        Command.validate_permission("propietario", self.permission("caja", "cancel_cierre"))
        Command.validate_permission("propietario", self.permission("operacion", "close_attention"))

    def test_mozo_recibe_solo_permisos_de_inicio_y_consulta_en_operacion(self):
        Command.validate_permission("mozo", self.permission("operacion", "start_assigned_attention"))
        Command.validate_permission("mozo", self.permission("operacion", "view_atencion"))
        with self.assertRaises(CommandError):
            Command.validate_permission("mozo", self.permission("operacion", "change_mesa"))

    def test_matriz_de_pedidos_y_comandas_limita_escrituras_por_rol(self):
        Command.validate_permission("mozo", self.permission("pedidos", "deliver_pedido"))
        Command.validate_permission("mozo", self.permission("comandas", "deliver_comanda"))
        Command.validate_permission("cocina", self.permission("comandas", "advance_comanda"))
        Command.validate_permission("barra", self.permission("comandas", "advance_comanda"))
        with self.assertRaises(CommandError):
            Command.validate_permission("cajero", self.permission("pedidos", "add_pedido"))

    def test_cajero_no_recibe_permisos_de_operacion(self):
        with self.assertRaises(CommandError):
            Command.validate_permission("cajero", self.permission("operacion", "change_atencion"))

    def test_contador_y_auditor_solo_reciben_consulta(self):
        for role_code in ("contador", "auditor"):
            with self.subTest(role=role_code):
                Command.validate_permission(role_code, self.permission("caja", "view_cierre"))
                with self.assertRaises(CommandError):
                    Command.validate_permission(role_code, self.permission("caja", "change_cierre"))

    def test_no_se_asignan_permisos_de_eliminacion_fisica(self):
        with self.assertRaises(CommandError):
            Command.validate_permission("propietario", self.permission("caja", "delete_cierre"))

    def test_cocina_y_barra_solo_reciben_permisos_de_su_flujo_filtrado(self):
        for role_code in ("cocina", "barra"):
            with self.subTest(role=role_code):
                Command.validate_permission(role_code, self.permission("comandas", "view_comanda"))
                Command.validate_permission(role_code, self.permission("comandas", "advance_comanda"))
                with self.assertRaises(CommandError):
                    Command.validate_permission(role_code, self.permission("comandas", "change_comanda"))

    def test_asignacion_de_roles_se_delega_solo_a_propietario_y_gerente(self):
        permission = self.permission("usuarios", "assign_user_roles")
        Command.validate_permission("propietario", permission)
        Command.validate_permission("gerente", permission)
        with self.assertRaises(CommandError):
            Command.validate_permission("supervisor", permission)


class RoleModelAPIPermissionTests(SimpleTestCase):
    class OrderModel:
        _meta = SimpleNamespace(app_label="pedidos", model_name="pedido")

    class RoleModel:
        _meta = SimpleNamespace(app_label="usuarios", model_name="rol")

    def setUp(self):
        self.factory = APIRequestFactory()
        self.permission = RoleModelPermissions()
        self.user = Mock(is_authenticated=True, pk=3)
        self.user.has_perm.return_value = True
        self.user.roles_asignados.filter.return_value.exists.return_value = False
        self.view = SimpleNamespace(queryset=SimpleNamespace(model=self.OrderModel), action="list")

    def request(self, method, path="/api/orders/"):
        request = getattr(self.factory, method.lower())(path)
        request.user = self.user
        return request

    def test_get_requiere_permiso_de_consulta(self):
        self.assertTrue(self.permission.has_permission(self.request("GET"), self.view))
        self.user.has_perm.assert_called_with("pedidos.view_pedido")

    def test_post_requiere_permiso_de_creacion(self):
        self.view.action = "create"
        self.assertTrue(self.permission.has_permission(self.request("POST"), self.view))
        self.user.has_perm.assert_called_with("pedidos.add_pedido")

    def test_delete_api_siempre_se_deniega_para_conservar_historial(self):
        self.view.action = "destroy"
        self.assertFalse(self.permission.has_permission(self.request("DELETE"), self.view))

    def test_anulacion_no_se_trata_como_creacion(self):
        self.view.action = "anular"
        self.assertFalse(self.permission.has_permission(self.request("POST"), self.view))
        self.view.role_action_permissions = {"anular": "pedidos.cancel_pedido"}
        self.assertTrue(self.permission.has_permission(self.request("POST"), self.view))
        self.user.has_perm.assert_called_with("pedidos.cancel_pedido")

    def test_api_no_puede_modificar_roles_ni_cuentas(self):
        self.view.queryset = SimpleNamespace(model=self.RoleModel)
        self.view.action = "create"
        self.assertFalse(self.permission.has_permission(self.request("POST"), self.view))


class CurrentUserAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        User = get_user_model()
        self.user = User.objects.create_user(username="perfil-operativo", first_name="Ana")
        self.admin = User.objects.create_superuser(username="perfil-admin")
        role, _ = Rol.objects.get_or_create(codigo=CodigoRol.MOZO)
        UsuarioRol.asignar(actor=self.admin, usuario=self.user, rol=role)

    def test_endpoint_exige_jwt_o_sesion_autenticada(self):
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)
        self.client.force_authenticate(self.user)
        response = self.client.get("/api/auth/me/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["first_name"], "Ana")
        self.assertEqual(response.data["roles"], [{"codigo": "mozo", "nombre": "Mozo"}])


class SeedRolePermissionsTests(TestCase):
    def test_comando_asigna_matriz_existente_sin_duplicar_y_respeta_estaciones(self):
        call_command("seed_roles", verbosity=0)
        call_command("seed_role_permissions", verbosity=0)
        cocina = Rol.objects.get(codigo=CodigoRol.COCINA)
        first_ids = set(cocina.permisos.values_list("pk", flat=True))
        call_command("seed_role_permissions", verbosity=0)
        self.assertEqual(set(cocina.permisos.values_list("pk", flat=True)), first_ids)
        self.assertTrue(cocina.permisos.filter(codename="advance_comanda").exists())
        self.assertTrue(cocina.permisos.filter(codename="view_comanda").exists())
        self.assertFalse(cocina.permisos.filter(codename__startswith="change_").exists())
        self.assertFalse(cocina.permisos.filter(codename__startswith="delete_").exists())
        cashier = Rol.objects.get(codigo=CodigoRol.CAJERO)
        self.assertTrue(cashier.permisos.filter(codename="add_pago").exists())
        self.assertFalse(cashier.permisos.filter(content_type__app_label="operacion").exists())
        owner = Rol.objects.get(codigo=CodigoRol.PROPIETARIO)
        self.assertTrue(owner.permisos.filter(codename="assign_user_roles").exists())


class UsuarioAdminAPITests(TestCase):
    def setUp(self):
        call_command("seed_roles")
        call_command("seed_role_permissions")
        self.client = APIClient()
        self.superuser = Usuario.objects.create_superuser("admin_tech", "admin@capricho.local", "AdminPass123!")
        self.owner = Usuario.objects.create_user("owner_api", "owner@capricho.local", "OwnerPass123!")
        self.owner_role = Rol.objects.get(codigo=CodigoRol.PROPIETARIO)
        self.mozo_role = Rol.objects.get(codigo=CodigoRol.MOZO)
        UsuarioRol.asignar(actor=self.superuser, usuario=self.owner, rol=self.owner_role)

    def test_propietario_crea_usuario_y_asigna_y_revoca_rol(self):
        self.client.force_authenticate(user=self.owner)
        res = self.client.post("/api/usuarios/usuarios/", {
            "username": "mozo_nuevo",
            "password": "MozoPass123!",
            "first_name": "Carlos",
            "last_name": "Pérez",
            "email": "carlos@capricho.local",
        }, format="json")
        self.assertEqual(res.status_code, 201)
        user_id = res.data["id"]

        res_assign = self.client.post(f"/api/usuarios/usuarios/{user_id}/asignar-rol/", {
            "rol_id": self.mozo_role.pk,
        }, format="json")
        self.assertEqual(res_assign.status_code, 200)
        self.assertEqual([r["codigo"] for r in res_assign.data["roles"]], [CodigoRol.MOZO])

        res_revoke = self.client.post(f"/api/usuarios/usuarios/{user_id}/revocar-rol/", {
            "rol_id": self.mozo_role.pk,
        }, format="json")
        self.assertEqual(res_revoke.status_code, 200)
        self.assertEqual(res_revoke.data["roles"], [])

    def test_propietario_no_puede_autoasignarse_rol_via_api(self):
        self.client.force_authenticate(user=self.owner)
        res = self.client.post(f"/api/usuarios/usuarios/{self.owner.pk}/asignar-rol/", {
            "rol_id": self.mozo_role.pk,
        }, format="json")
        self.assertEqual(res.status_code, 403)

    def test_mozo_no_puede_crear_usuarios_ni_asignar_roles(self):
        mozo = Usuario.objects.create_user("mozo_uno", "m1@capricho.local", "MozoPass123!")
        UsuarioRol.asignar(actor=self.owner, usuario=mozo, rol=self.mozo_role)
        self.client.force_authenticate(user=mozo)
        res = self.client.post("/api/usuarios/usuarios/", {
            "username": "otro",
            "password": "OtroPass123!",
        }, format="json")
        self.assertEqual(res.status_code, 403)
