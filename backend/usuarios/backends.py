"""Backend de permisos Django que combina permisos directos, grupos y roles."""

from django.contrib.auth.backends import ModelBackend


class RoleModelBackend(ModelBackend):
    """Integra los permisos de roles en has_perm()/get_all_permissions()."""

    def get_user_permissions(self, user_obj, obj=None):
        permissions = super().get_user_permissions(user_obj, obj)
        if obj is not None or not user_obj.pk:
            return permissions
        return permissions | user_obj.get_role_permissions()
