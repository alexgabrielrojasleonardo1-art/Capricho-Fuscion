from usuarios.models import CodigoRol
from usuarios.permissions import RoleModelPermissions


class ComandaPermissions(RoleModelPermissions):
    READ_ROLES = {
        CodigoRol.PROPIETARIO, CodigoRol.GERENTE, CodigoRol.SUPERVISOR,
        CodigoRol.MOZO, CodigoRol.COCINA, CodigoRol.BARRA,
    }
    PREPARATION_ROLES = {CodigoRol.PROPIETARIO, CodigoRol.GERENTE, CodigoRol.SUPERVISOR,
                         CodigoRol.COCINA, CodigoRol.BARRA}
    DELIVERY_ROLES = {CodigoRol.PROPIETARIO, CodigoRol.GERENTE, CodigoRol.SUPERVISOR, CodigoRol.MOZO}

    @staticmethod
    def _roles(user):
        if not getattr(user, "pk", None):
            return set()
        return set(user.roles_asignados.filter(activo=True).values_list("rol__codigo", flat=True))

    def has_permission(self, request, view):
        model = self._model_for_view(view)
        if model is None or model._meta.app_label != "comandas":
            return super().has_permission(request, view)
        if getattr(request.user, "is_superuser", False):
            return super().has_permission(request, view)
        roles = self._roles(request.user)
        action = getattr(view, "action", None)
        if action in {"list", "retrieve"}:
            allowed = bool(self.READ_ROLES & roles)
        elif action == "avanzar":
            allowed = bool(self.PREPARATION_ROLES & roles)
        elif action == "entregar":
            allowed = bool(self.DELIVERY_ROLES & roles)
        else:
            allowed = False
        return allowed and super().has_permission(request, view)
