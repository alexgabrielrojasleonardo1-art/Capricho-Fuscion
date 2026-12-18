"""Asigna permisos Django existentes a roles respetando la matriz aprobada."""

from django.contrib.auth.models import Permission
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from usuarios.models import CodigoRol, Rol


ALL_OPERATIONAL_ACTIONS = {"view", "add", "change", "cancel", "manage", "start", "close", "approve", "advance", "deliver"}
ALL_FUNCTIONAL_APPS = {"catalogo", "operacion", "pedidos", "comandas", "caja"}
READ_ONLY_APPS = ALL_FUNCTIONAL_APPS | {"auditoria"}

# Aplicación y tipo de acción permitidos para cada rol. Los códigos concretos
# se pasan al comando solo cuando existan permisos Django de modelos reales.
ROLE_POLICY = {
    CodigoRol.PROPIETARIO: {
        **{app: ALL_OPERATIONAL_ACTIONS for app in ALL_FUNCTIONAL_APPS},
        "usuarios": {"view", "add", "change", "assign"},
        "auditoria": {"view"},
    },
    CodigoRol.GERENTE: {
        **{app: ALL_OPERATIONAL_ACTIONS for app in ALL_FUNCTIONAL_APPS},
        "usuarios": {"view", "add", "change", "assign"},
        "auditoria": {"view"},
    },
    CodigoRol.SUPERVISOR: {
        "catalogo": {"view"},
        "operacion": {"view", "add", "change"},
        "pedidos": {"view", "add", "change", "cancel", "deliver"},
        "comandas": {"view", "advance", "deliver"},
        "caja": {"view"},
        "auditoria": {"view"},
    },
    CodigoRol.CAJERO: {
        "catalogo": {"view"},
        # Cajero consulta consumos desde Caja; no modifica pedidos desde el API general.
        "pedidos": {"view"},
        "caja": {"view", "add", "change", "cancel", "manage"},
    },
    CodigoRol.ALMACENERO: {
        "catalogo": {"view"},
        "operacion": {"view", "add", "change"},
    },
    CodigoRol.COMPRAS: {
        "catalogo": {"view"},
        "operacion": {"view", "add", "change", "cancel", "manage"},
    },
    CodigoRol.CONTADOR: {app: {"view"} for app in READ_ONLY_APPS},
    CodigoRol.AUDITOR: {app: {"view"} for app in READ_ONLY_APPS},
    CodigoRol.MOZO: {
        "catalogo": {"view"},
        "operacion": {"view", "start"},
        "pedidos": {"view", "add", "change", "cancel", "deliver", "approve"},
        "comandas": {"view", "deliver"},
    },
    CodigoRol.COCINA: {"comandas": {"view", "advance"}},
    CodigoRol.BARRA: {"comandas": {"view", "advance"}},
}

ROLE_ASSIGNMENT_PERMISSIONS = {
    CodigoRol.PROPIETARIO,
    CodigoRol.GERENTE,
}


class Command(BaseCommand):
    help = "Añade permisos Django existentes a un rol sin duplicar ni reemplazar otros permisos."

    def add_arguments(self, parser):
        parser.add_argument("rol", choices=[code for code, _label in CodigoRol.choices])
        parser.add_argument(
            "permisos",
            nargs="+",
            help="Permisos existentes en formato app_label.codename.",
        )

    @staticmethod
    def validate_permission(role_code, permission):
        app_label = permission.content_type.app_label
        codename = permission.codename

        if app_label == "usuarios" and codename in {"assign_user_roles", "view_all_user_roles"}:
            if role_code in ROLE_ASSIGNMENT_PERMISSIONS:
                return
            raise CommandError("Solo Propietario y Gerente pueden recibir permisos de asignación de roles.")

        if app_label == "comandas" and role_code in {CodigoRol.COCINA, CodigoRol.BARRA}:
            if codename not in {"view_comanda", "advance_comanda"}:
                raise CommandError("Cocina y Barra sólo reciben consulta/avance filtrado por su estación.")

        if codename.startswith("delete_"):
            raise CommandError("La política conserva el historial: no se asignan permisos de eliminación física.")

        action = codename.split("_", 1)[0]
        if action not in {"view", "add", "change", "cancel", "manage", "start", "close", "approve", "advance", "deliver"}:
            raise CommandError(f"Acción no permitida en una asignación de rol: {codename}.")

        allowed_actions = ROLE_POLICY[role_code].get(app_label, set())
        if action not in allowed_actions:
            raise CommandError(f"La matriz no permite {action} en {app_label} para {role_code}.")

    @transaction.atomic
    def handle(self, *args, **options):
        role_code = options["rol"]
        role = Rol.objects.get(codigo=role_code)
        permission_refs = sorted(set(options["permisos"]))
        permissions = []

        for permission_ref in permission_refs:
            try:
                app_label, codename = permission_ref.split(".", 1)
            except ValueError as error:
                raise CommandError(f"Formato inválido: {permission_ref}; usa app_label.codename.") from error
            try:
                permission = Permission.objects.select_related("content_type").get(
                    content_type__app_label=app_label,
                    codename=codename,
                )
            except Permission.DoesNotExist as error:
                raise CommandError(f"El permiso no existe en Django: {permission_ref}.") from error
            except Permission.MultipleObjectsReturned as error:
                raise CommandError(f"Permiso ambiguo; indica un codename único: {permission_ref}.") from error
            self.validate_permission(role_code, permission)
            permissions.append(permission)

        role.permisos.add(*permissions)
        self.stdout.write(self.style.SUCCESS(
            f"Permisos solicitados: {len(permissions)}; asignación idempotente completada para {role}."
        ))
