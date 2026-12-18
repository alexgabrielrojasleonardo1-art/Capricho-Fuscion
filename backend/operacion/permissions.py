from usuarios.models import CodigoRol
from usuarios.permissions import RoleModelPermissions


class OperacionRolePermissions(RoleModelPermissions):
    """Aplica la matriz por modelo y deja las operaciones del Mozo bajo alcance de fila."""

    READ_ROLES = {
        CodigoRol.PROPIETARIO,
        CodigoRol.GERENTE,
        CodigoRol.SUPERVISOR,
        CodigoRol.MOZO,
        CodigoRol.CONTADOR,
        CodigoRol.AUDITOR,
    }
    TABLE_ADMIN_ROLES = {
        CodigoRol.PROPIETARIO,
        CodigoRol.GERENTE,
        CodigoRol.SUPERVISOR,
    }
    ATTENTION_CANCEL_ROLES = {CodigoRol.PROPIETARIO, CodigoRol.GERENTE}

    @staticmethod
    def _active_roles(user):
        if not getattr(user, "pk", None):
            return set()
        return set(user.roles_asignados.filter(activo=True).values_list("rol__codigo", flat=True))

    def has_permission(self, request, view):
        model = self._model_for_view(view)
        if model is None or model._meta.app_label != "operacion":
            return super().has_permission(request, view)

        user = request.user
        if getattr(user, "is_superuser", False):
            return super().has_permission(request, view)
        roles = self._active_roles(user)
        action = getattr(view, "action", None)
        model_name = model._meta.model_name
        read_action = action in {"list", "retrieve"}

        if read_action:
            if not self.READ_ROLES.intersection(roles):
                return False
        elif action == "mozos_disponibles":
            if not self.TABLE_ADMIN_ROLES.intersection(roles):
                return False
        elif model_name == "mesa" and action in {"create", "update", "partial_update", "asignar_mozo"}:
            if not self.TABLE_ADMIN_ROLES.intersection(roles):
                return False
        elif action == "iniciar_atencion":
            if not self.TABLE_ADMIN_ROLES.intersection(roles) and CodigoRol.MOZO not in roles:
                return False
        elif action == "transicionar":
            if not self.TABLE_ADMIN_ROLES.intersection(roles):
                return False
        elif model_name == "atencion" and action == "anular":
            if not self.ATTENTION_CANCEL_ROLES.intersection(roles):
                return False
        else:
            return False

        return super().has_permission(request, view)
