from django.contrib import admin

from .models import Categoria, EstacionPreparacion, Producto


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "activa", "actualizada_en")
    search_fields = ("nombre",)
    list_filter = ("activa",)


@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = ("nombre", "categoria", "precio", "disponible", "modalidad_preparacion")
    search_fields = ("nombre", "categoria__nombre")
    list_filter = ("categoria", "disponible", "modalidad_preparacion", "estaciones")
    filter_horizontal = ("estaciones",)


@admin.register(EstacionPreparacion)
class EstacionPreparacionAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nombre", "activa")
    readonly_fields = ("codigo", "nombre", "activa")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return False
