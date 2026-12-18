from django.contrib import admin

from .models import Caja, Pago


@admin.register(Caja)
class CajaAdmin(admin.ModelAdmin):
    list_display = ("id", "estado", "abierta_por", "abierta_en", "monto_apertura", "monto_cierre_declarado")
    list_filter = ("estado",)
    readonly_fields = ("estado", "abierta_por", "abierta_en", "monto_apertura", "cerrada_por", "cerrada_en")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Pago)
class PagoAdmin(admin.ModelAdmin):
    list_display = ("id", "atencion", "monto", "metodo", "estado", "registrado_por", "registrado_en")
    list_filter = ("estado", "metodo")
    readonly_fields = tuple(field.name for field in Pago._meta.fields)

    def has_delete_permission(self, request, obj=None):
        return False
