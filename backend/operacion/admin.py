from django.contrib import admin

from .models import Atencion, Mesa


@admin.register(Mesa)
class MesaAdmin(admin.ModelAdmin):
    list_display = ("numero", "capacidad", "estado", "mozo_asignado")
    list_filter = ("estado",)
    search_fields = ("numero", "mozo_asignado__username")
    readonly_fields = tuple(field.name for field in Mesa._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Atencion)
class AtencionAdmin(admin.ModelAdmin):
    list_display = ("id", "mesa", "mozo", "estado", "iniciada_en", "finalizada_en")
    list_filter = ("estado",)
    readonly_fields = tuple(field.name for field in Atencion._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return False
