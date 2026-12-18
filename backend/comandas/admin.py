from django.contrib import admin

from .models import Comanda, ComandaItem


class ComandaItemInline(admin.TabularInline):
    model = ComandaItem
    extra = 0
    can_delete = False
    readonly_fields = tuple(field.name for field in ComandaItem._meta.fields)

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Comanda)
class ComandaAdmin(admin.ModelAdmin):
    list_display = ("id", "pedido", "estacion", "estado", "creada_en")
    list_filter = ("estacion", "estado", "creada_en")
    readonly_fields = tuple(field.name for field in Comanda._meta.fields)
    inlines = (ComandaItemInline,)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.method in {"GET", "HEAD", "OPTIONS"}

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ComandaItem)
class ComandaItemAdmin(admin.ModelAdmin):
    list_display = ("id", "comanda", "nombre_producto", "cantidad")
    readonly_fields = tuple(field.name for field in ComandaItem._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.method in {"GET", "HEAD", "OPTIONS"}

    def has_delete_permission(self, request, obj=None):
        return False
