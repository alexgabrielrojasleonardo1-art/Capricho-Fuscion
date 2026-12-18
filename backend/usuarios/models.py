"""Usuarios, roles y asignaciones para el control de acceso."""

from django.contrib.auth.models import AbstractUser, UserManager
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import models, transaction


class CodigoRol(models.TextChoices):
    PROPIETARIO = "propietario", "Propietario"
    GERENTE = "gerente", "Gerente"
    SUPERVISOR = "supervisor", "Supervisor"
    CAJERO = "cajero", "Cajero"
    ALMACENERO = "almacenero", "Almacenero"
    COMPRAS = "compras", "Compras"
    CONTADOR = "contador", "Contador"
    AUDITOR = "auditor", "Auditor"
    MOZO = "mozo", "Mozo"
    COCINA = "cocina", "Cocina"
    BARRA = "barra", "Barra"


class UsuarioQuerySet(models.QuerySet):
    def delete(self):
        raise PermissionDenied("Las cuentas de trabajadores se desactivan; no se eliminan físicamente.")


class UsuarioManager(UserManager.from_queryset(UsuarioQuerySet)):
    pass


class Usuario(AbstractUser):
    """Usuario de Django; se conservan sus campos y permisos estándar."""

    objects = UsuarioManager()

    SOLO_LECTURA = {CodigoRol.CONTADOR, CodigoRol.AUDITOR}
    APPS_FUNCIONALES = {"catalogo", "operacion", "pedidos", "comandas", "caja", "auditoria"}

    def get_user_permissions(self, obj=None):
        """Incluye permisos de los roles activos en el backend de permisos Django."""
        if not self.pk:
            return set()
        permissions = super().get_user_permissions(obj)
        if obj is not None:
            return permissions

        return permissions | self.get_role_permissions()

    def get_role_permissions(self):
        """Devuelve los permisos globales concedidos por los roles activos."""
        if not self.pk:
            return set()
        role_permissions = self.roles_asignados.filter(
            activo=True,
            rol__permisos__content_type__isnull=False,
        ).values_list("rol__permisos__content_type__app_label", "rol__permisos__codename")
        return {f"{app_label}.{codename}" for app_label, codename in role_permissions}

    @staticmethod
    def permiso_bloqueado_por_rol(permiso, codigos_rol):
        """Contador y Auditor son de solo lectura incluso si acumulan otros roles."""
        app_label, separator, codename = permiso.partition(".")
        if not separator or app_label not in Usuario.APPS_FUNCIONALES:
            return False
        return (
            codename.split("_", 1)[0] != "view"
            and bool(Usuario.SOLO_LECTURA.intersection(codigos_rol))
        )

    def has_perm(self, perm, obj=None):
        if perm and self.pk and self.is_active and not self.is_superuser:
            app_label, separator, codename = perm.partition(".")
            if (
                separator
                and app_label in Usuario.APPS_FUNCIONALES
                and not codename.startswith("view_")
            ):
                role_codes = self.roles_asignados.filter(activo=True).values_list(
                    "rol__codigo", flat=True
                )
                if Usuario.permiso_bloqueado_por_rol(perm, role_codes):
                    return False
        return super().has_perm(perm, obj)

    def delete(self, *args, **kwargs):
        raise PermissionDenied("Las cuentas de trabajadores se desactivan; no se eliminan físicamente.")


class Rol(models.Model):
    """Rol predefinido con permisos Django explícitos."""

    codigo = models.CharField(max_length=20, choices=CodigoRol.choices, unique=True)
    permisos = models.ManyToManyField(
        "auth.Permission",
        blank=True,
        related_name="roles_capricho",
        help_text="Permisos de Django que se conceden a las personas con este rol.",
    )

    class Meta:
        verbose_name = "rol"
        verbose_name_plural = "roles"
        ordering = ("codigo",)
        permissions = [
            ("assign_user_roles", "Puede asignar roles a usuarios"),
        ]

    def __str__(self):
        return self.get_codigo_display()


class UsuarioRol(models.Model):
    """Asignación auditable y revocable de un rol a un usuario."""

    usuario = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name="roles_asignados")
    rol = models.ForeignKey(Rol, on_delete=models.PROTECT, related_name="asignaciones")
    asignado_por = models.ForeignKey(
        Usuario,
        on_delete=models.PROTECT,
        related_name="roles_asignados_por",
    )
    asignado_en = models.DateTimeField(auto_now_add=True)
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "asignación de rol"
        verbose_name_plural = "asignaciones de roles"
        ordering = ("usuario__username", "rol__codigo")
        constraints = [
            models.UniqueConstraint(fields=("usuario", "rol"), name="uniq_usuario_rol"),
        ]
        permissions = [
            ("view_all_user_roles", "Puede consultar las asignaciones de todos los usuarios"),
        ]

    def __str__(self):
        estado = "activo" if self.activo else "revocado"
        return f"{self.usuario} — {self.rol} ({estado})"

    @staticmethod
    def _validar_actor(actor, usuario, rol, *, validar_escalada=True, permitir_propio=False):
        """Exige autorización y bloquea autoasignación y escalada de permisos."""
        if not getattr(actor, "is_authenticated", False):
            raise PermissionDenied("Se requiere un usuario autenticado para asignar roles.")
        if getattr(actor, "is_superuser", False):
            return
        if not actor.has_perm("usuarios.assign_user_roles"):
            raise PermissionDenied("No tienes permiso para asignar roles.")
        if actor.pk == usuario.pk and not permitir_propio:
            raise PermissionDenied("No puedes asignarte roles a ti mismo.")

        if not validar_escalada:
            return

        permisos_del_rol = {
            f"{app_label}.{codename}"
            for app_label, codename in rol.permisos.values_list(
                "content_type__app_label", "codename"
            )
        }
        if any(not actor.has_perm(permission) for permission in permisos_del_rol):
            raise PermissionDenied("No puedes asignar permisos que tú mismo no tienes.")

    @classmethod
    @transaction.atomic
    def asignar(cls, *, actor, usuario, rol):
        """Asigna o reactiva un rol después de validar al actor."""
        cls._validar_actor(actor, usuario, rol)
        asignacion = cls.objects.filter(usuario=usuario, rol=rol).first()
        if asignacion is None:
            asignacion = cls(
                usuario=usuario,
                rol=rol,
                asignado_por=actor,
                activo=True,
            )
            asignacion._actor_autorizado = actor
            asignacion.save(force_insert=True)
        elif not asignacion.activo:
            asignacion.activo = True
            asignacion.asignado_por = actor
            asignacion._actor_autorizado = actor
            asignacion.save(update_fields=("activo", "asignado_por"))
        return asignacion

    @classmethod
    @transaction.atomic
    def revocar(cls, *, actor, usuario, rol):
        """Revoca la asignación conservando su registro para auditoría."""
        cls._validar_actor(actor, usuario, rol, validar_escalada=False, permitir_propio=True)
        asignacion = cls.objects.select_for_update().get(usuario=usuario, rol=rol)
        if asignacion.activo:
            asignacion.activo = False
            asignacion.asignado_por = actor
            asignacion._actor_autorizado = actor
            asignacion.save(update_fields=("activo", "asignado_por"))
        return asignacion

    def save(self, *args, **kwargs):
        actor = getattr(self, "_actor_autorizado", None)
        if actor is None:
            raise PermissionDenied("Usa UsuarioRol.asignar() o UsuarioRol.revocar() para modificar asignaciones.")
        es_revocacion = not self.activo
        self._validar_actor(
            actor,
            self.usuario,
            self.rol,
            validar_escalada=not es_revocacion,
            permitir_propio=es_revocacion,
        )
        if self.asignado_por_id != actor.pk:
            raise ValidationError({"asignado_por": "Debe coincidir con la persona que autorizó el cambio."})
        return super().save(*args, **kwargs)
