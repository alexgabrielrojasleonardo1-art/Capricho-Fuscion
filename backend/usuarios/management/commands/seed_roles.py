"""Crea los roles iniciales tras aplicar las migraciones aprobadas."""

from django.core.management.base import BaseCommand

from usuarios.models import CodigoRol, Rol


class Command(BaseCommand):
    help = "Crea los roles iniciales de Capricho Fusion sin asignar permisos."

    def handle(self, *args, **options):
        creados = 0
        for codigo, _nombre in CodigoRol.choices:
            _rol, creado = Rol.objects.get_or_create(codigo=codigo)
            creados += int(creado)

        self.stdout.write(self.style.SUCCESS(f"Roles creados: {creados}; existentes: {len(CodigoRol.choices) - creados}."))
