"""Permisos por defecto para endpoints REST basados en permisos Django."""

from rest_framework.permissions import BasePermission
from rest_framework.exceptions import PermissionDenied


class RoleModelPermissions(BasePermission):
    """Exige permisos de modelo; falla cerrado si el endpoint no declara un modelo."""

    message = "No tienes permiso para realizar esta operación."
    CRUD_ACTIONS = {"list", "retrieve", "create", "update", "partial_update", "destroy"}
    PRIVILEGE_MODELS = {
        ("usuarios", "rol"),
        ("usuarios", "usuariorol"),
        ("auth", "group"),
        ("auth", "permission"),
    }
    SOFT_DELETE_MODELS = {("catalogo", "categoria"), ("catalogo", "producto")}
    SCOPED_ROLES_BY_APP = {
        "operacion": {"mozo"},
        "pedidos": {"mozo"},
        "comandas": {"mozo", "cocina", "barra"},
    }

    @staticmethod
    def _model_for_view(view):
        queryset = getattr(view, "queryset", None)
        if queryset is None and hasattr(view, "get_queryset"):
            try:
                queryset = view.get_queryset()
            except (AttributeError, AssertionError, TypeError):
                return None
        return getattr(queryset, "model", None)

    @staticmethod
    def _permissions_for_action(view, action):
        configured = getattr(view, "role_action_permissions", {}).get(action)
        if configured is None:
            return None
        return (configured,) if isinstance(configured, str) else tuple(configured)

    @classmethod
    def _user_needs_object_scope(cls, user, app_label):
        role_codes = cls.SCOPED_ROLES_BY_APP.get(app_label)
        if not role_codes or not getattr(user, "pk", None):
            return False
        return user.roles_asignados.filter(activo=True, rol__codigo__in=role_codes).exists()

    def has_permission(self, request, view):
        user = request.user
        if not getattr(user, "is_authenticated", False):
            return False

        model = self._model_for_view(view)
        if model is None:
            return False
        opts = model._meta
        model_key = (opts.app_label, opts.model_name)
        action = getattr(view, "action", None)

        if request.method == "DELETE" and model_key not in self.SOFT_DELETE_MODELS:
            # El historial operativo se conserva; las bajas se modelan como anulaciones.
            return False

        if model_key in self.PRIVILEGE_MODELS and request.method not in {"GET", "HEAD", "OPTIONS"}:
            # Las asignaciones y permisos de roles solo se cambian mediante servicios autorizados.
            return False

        if self._user_needs_object_scope(user, opts.app_label):
            if action is None:
                return False
            if action in {"list"} and (
                not isinstance(view, ScopedRoleQuerysetMixin)
                or not callable(getattr(view, "role_queryset_scope", None))
            ):
                return False
            if action in {"create"}:
                create_scope = getattr(view, "role_create_scope", None)
                if not callable(create_scope) or not create_scope(user, request.data):
                    return False
            if action not in {"list", "create"}:
                if getattr(view, "detail", False):
                    if not callable(getattr(view, "role_object_scope", None)):
                        return False
                elif (
                    not isinstance(view, ScopedRoleQuerysetMixin)
                    or not callable(getattr(view, "role_queryset_scope", None))
                ):
                    return False

        required = self._permissions_for_action(view, action) if action else None
        if action and action not in self.CRUD_ACTIONS and required is None:
            # Las acciones de negocio (anular, cerrar, pagar, etc.) declaran su permiso exacto.
            return False

        if required is None:
            method_actions = {
                "GET": "view",
                "HEAD": "view",
                "OPTIONS": "view",
                "POST": "add",
                "PUT": "change",
                "PATCH": "change",
                "DELETE": "change",
            }
            action_prefix = method_actions.get(request.method)
            if action_prefix is None:
                return False
            required = (f"{opts.app_label}.{action_prefix}_{opts.model_name}",)

        return all(user.has_perm(permission) for permission in required)

    def has_object_permission(self, request, view, obj):
        model = self._model_for_view(view)
        if model is None or not self._user_needs_object_scope(request.user, model._meta.app_label):
            return True
        scope = getattr(view, "role_object_scope", None)
        return bool(scope and scope(request.user, obj))


class ScopedRoleQuerysetMixin:
    """Aplica obligatoriamente el alcance de fila para roles de estación o de salón."""

    def get_queryset(self):
        queryset = super().get_queryset()
        model = getattr(queryset, "model", None)
        if model is None or not RoleModelPermissions._user_needs_object_scope(
            self.request.user, model._meta.app_label
        ):
            return queryset

        scope = getattr(self, "role_queryset_scope", None)
        if not callable(scope):
            raise PermissionDenied("Este endpoint requiere un filtro de alcance por usuario o estación.")
        return scope(self.request.user, queryset)
