"""Crea de forma idempotente el primer Supervisor usando variables de entorno."""

import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from usuarios.models import CodigoRol, Rol, UsuarioRol

Usuario = get_user_model()


class Command(BaseCommand):
    help = "Crea el primer usuario Supervisor si INITIAL_SUPERVISOR_USERNAME e INITIAL_SUPERVISOR_PASSWORD están definidos."

    @transaction.atomic
    def handle(self, *args, **options):
        username = os.getenv("INITIAL_SUPERVISOR_USERNAME", "").strip()
        password = os.getenv("INITIAL_SUPERVISOR_PASSWORD", "")
        if not username or not password:
            self.stdout.write("seed_supervisor: variables INITIAL_SUPERVISOR_* no definidas; omitido.")
            return

        rol_supervisor, _ = Rol.objects.get_or_create(codigo=CodigoRol.SUPERVISOR)
        usuario = Usuario.objects.filter(username=username).first()
        if usuario is None:
            usuario = Usuario.objects.create_user(username=username, password=password)
            actor = Usuario.objects.filter(is_superuser=True).first() or usuario
            asignacion = UsuarioRol(
                usuario=usuario,
                rol=rol_supervisor,
                asignado_por=actor,
                activo=True,
            )
            asignacion._actor_autorizado = actor
            asignacion.save(force_insert=True)
            self.stdout.write(self.style.SUCCESS(f"Supervisor inicial '{username}' creado con rol Supervisor."))
            return

        if not usuario.roles_asignados.filter(rol=rol_supervisor, activo=True).exists():
            actor = Usuario.objects.filter(is_superuser=True).first() or usuario
            asignacion = usuario.roles_asignados.filter(rol=rol_supervisor).first()
            if asignacion is None:
                asignacion = UsuarioRol(
                    usuario=usuario,
                    rol=rol_supervisor,
                    asignado_por=actor,
                    activo=True,
                )
                asignacion._actor_autorizado = actor
                asignacion.save(force_insert=True)
            else:
                asignacion.activo = True
                asignacion.asignado_por = actor
                asignacion._actor_autorizado = actor
                asignacion.save(update_fields=("activo", "asignado_por"))
            self.stdout.write(self.style.SUCCESS(f"Rol Supervisor asignado a '{username}'."))
        else:
            self.stdout.write(f"seed_supervisor: '{username}' ya existe con rol Supervisor.")
