from usuarios.models import CodigoRol
from usuarios.permissions import RoleModelPermissions


class PedidoPermissions(RoleModelPermissions):
    """La API operativa no concede a Cajero acceso general de escritura a Pedidos."""

    READ_ROLES = {
        CodigoRol.PROPIETARIO, CodigoRol.GERENTE, CodigoRol.SUPERVISOR,
        CodigoRol.MOZO, CodigoRol.CAJERO, CodigoRol.CONTADOR, CodigoRol.AUDITOR,
    }
    WRITE_ROLES = {CodigoRol.PROPIETARIO, CodigoRol.GERENTE, CodigoRol.SUPERVISOR, CodigoRol.MOZO}
    CANCEL_ROLES = {CodigoRol.PROPIETARIO, CodigoRol.GERENTE, CodigoRol.SUPERVISOR, CodigoRol.MOZO}

    @staticmethod
    def _roles(user):
        if not getattr(user, "pk", None):
            return set()
        return set(user.roles_asignados.filter(activo=True).values_list("rol__codigo", flat=True))

    def has_permission(self, request, view):
        model = self._model_for_view(view)
        if model is None or model._meta.app_label != "pedidos":
            return super().has_permission(request, view)
        if getattr(request.user, "is_superuser", False):
            return super().has_permission(request, view)
        roles = self._roles(request.user)
        action = getattr(view, "action", None)
        if action in {"list", "retrieve"}:
            permitted = bool(self.READ_ROLES.intersection(roles))
        elif action in {"create", "partial_update"}:
            permitted = bool(self.WRITE_ROLES.intersection(roles))
        elif action == "entregar":
            permitted = bool(self.WRITE_ROLES.intersection(roles))
        elif action == "anular":
            permitted = bool(self.CANCEL_ROLES.intersection(roles))
        elif action == "aprobar":
            permitted = bool(self.WRITE_ROLES.intersection(roles))
        else:
            permitted = False
        return permitted and super().has_permission(request, view)
