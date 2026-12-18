from usuarios.models import CodigoRol
from usuarios.permissions import RoleModelPermissions


class CajaPermissions(RoleModelPermissions):
    READ_ROLES = {
        CodigoRol.PROPIETARIO, CodigoRol.GERENTE, CodigoRol.SUPERVISOR,
        CodigoRol.CAJERO, CodigoRol.CONTADOR, CodigoRol.AUDITOR,
    }
    WRITE_ROLES = {CodigoRol.PROPIETARIO, CodigoRol.GERENTE, CodigoRol.CAJERO}

    @staticmethod
    def roles(user):
        if not getattr(user, "pk", None):
            return set()
        return set(user.roles_asignados.filter(activo=True).values_list("rol__codigo", flat=True))

    def has_permission(self, request, view):
        if getattr(request.user, "is_superuser", False):
            return super().has_permission(request, view)
        roles = self.roles(request.user)
        action = getattr(view, "action", None)
        if action in {"list", "retrieve", "saldo_atencion", "atenciones_abiertas"}:
            return bool(self.READ_ROLES & roles) and super().has_permission(request, view)
        if action in {"create", "abrir", "cerrar", "anular", "cerrar_atencion"}:
            return bool(self.WRITE_ROLES & roles) and super().has_permission(request, view)
        return False
