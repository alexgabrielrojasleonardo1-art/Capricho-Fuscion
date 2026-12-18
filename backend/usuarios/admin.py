"""Administración restringida de roles y sus asignaciones."""

from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied

from .models import Rol, UsuarioRol


@admin.register(Rol)
class RolAdmin(admin.ModelAdmin):
    list_display = ("codigo",)
    filter_horizontal = ("permisos",)

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.action(description="Revocar roles seleccionados")
def revocar_roles(modeladmin, request, queryset):
    for asignacion in queryset:
        try:
            UsuarioRol.revocar(
                actor=request.user,
                usuario=asignacion.usuario,
                rol=asignacion.rol,
            )
        except PermissionDenied as error:
            modeladmin.message_user(request, str(error), level=messages.ERROR)


@admin.register(UsuarioRol)
class UsuarioRolAdmin(admin.ModelAdmin):
    list_display = ("usuario", "rol", "activo", "asignado_por", "asignado_en")
    list_filter = ("activo", "rol")
    search_fields = ("usuario__username", "usuario__email")
    readonly_fields = ("asignado_en",)
    actions = (revocar_roles,)
    fields = ("usuario", "rol", "activo", "asignado_por", "asignado_en")

    def has_module_permission(self, request):
        return request.user.is_superuser or request.user.has_perm("usuarios.assign_user_roles")

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request) or request.user.has_perm("usuarios.view_all_user_roles")

    def has_add_permission(self, request):
        return self.has_module_permission(request)

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        if request.user.is_superuser or request.user.has_perm("usuarios.view_all_user_roles"):
            return queryset
        return queryset.filter(usuario=request.user)

    def save_model(self, request, obj, form, change):
        if change:
            raise PermissionDenied("Las asignaciones existentes no se editan; usa la acción de revocación.")
        asignacion = UsuarioRol.asignar(
            actor=request.user,
            usuario=obj.usuario,
            rol=obj.rol,
        )
        obj.pk = asignacion.pk
