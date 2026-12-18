"""Completa la matriz de permisos de roles con permisos existentes, sin duplicar."""

from django.contrib.auth.models import Permission
from django.core.management.base import BaseCommand
from django.db import transaction

from usuarios.management.commands.assign_role_permissions import Command as AssignCommand, ROLE_POLICY
from usuarios.models import CodigoRol, Rol


class Command(BaseCommand):
    help = "Asigna de forma idempotente permisos funcionales existentes conforme a ROLE_POLICY."

    @transaction.atomic
    def handle(self, *args, **options):
        total = 0
        for role_code, _label in CodigoRol.choices:
            role, _ = Rol.objects.get_or_create(codigo=role_code)
            refs = ROLE_POLICY.get(role_code, {})
            permissions = []
            for app_label, allowed_actions in refs.items():
                for permission in Permission.objects.select_related("content_type").filter(
                    content_type__app_label=app_label
                ):
                    action = permission.codename.split("_", 1)[0]
                    if action not in allowed_actions:
                        continue
                    if role_code in {CodigoRol.COCINA, CodigoRol.BARRA} and permission.codename not in {
                        "view_comanda", "advance_comanda",
                    }:
                        continue
                    AssignCommand.validate_permission(role_code, permission)
                    permissions.append(permission)
            unique = {permission.pk: permission for permission in permissions}
            role.permisos.add(*unique.values())
            total += len(unique)
            self.stdout.write(f"{role.get_codigo_display()}: {len(unique)} permisos comprobados.")
        self.stdout.write(self.style.SUCCESS(
            f"Permisos verificados: {total}; asignación idempotente completada para {len(CodigoRol.choices)} roles."
        ))
