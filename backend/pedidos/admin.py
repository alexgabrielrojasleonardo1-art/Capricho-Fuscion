from django.contrib import admin

from .models import LineaPedido, Pedido


class LineaPedidoInline(admin.TabularInline):
    model = LineaPedido
    extra = 0
    can_delete = False
    readonly_fields = tuple(field.name for field in LineaPedido._meta.fields)

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    list_display = ("id", "atencion", "origen", "estado", "creado_por", "creado_en")
    list_filter = ("origen", "estado", "creado_en")
    readonly_fields = tuple(field.name for field in Pedido._meta.fields)
    inlines = (LineaPedidoInline,)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.method in {"GET", "HEAD", "OPTIONS"}

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(LineaPedido)
class LineaPedidoAdmin(admin.ModelAdmin):
    list_display = ("id", "pedido", "nombre_producto", "cantidad", "precio_unitario", "vigente")
    readonly_fields = tuple(field.name for field in LineaPedido._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.method in {"GET", "HEAD", "OPTIONS"}

    def has_delete_permission(self, request, obj=None):
        return False
