from decimal import Decimal

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .models import Caja, MetodoPago, Pago


class CajaSerializer(serializers.ModelSerializer):
    diferencia_cierre = serializers.SerializerMethodField()

    class Meta:
        model = Caja
        fields = (
            "id", "estado", "abierta_por", "abierta_en", "monto_apertura", "cerrada_por",
            "cerrada_en", "monto_cierre_declarado", "monto_cierre_esperado", "diferencia_cierre",
        )
        read_only_fields = fields

    @extend_schema_field(OpenApiTypes.DECIMAL)
    def get_diferencia_cierre(self, caja) -> Decimal | None:
        if caja.monto_cierre_esperado is None or caja.monto_cierre_declarado is None:
            return None
        return caja.monto_cierre_declarado - caja.monto_cierre_esperado


class AbrirCajaSerializer(serializers.Serializer):
    monto_apertura = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)


class CerrarCajaSerializer(serializers.Serializer):
    monto_declarado = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)


class PagoCreateSerializer(serializers.Serializer):
    atencion = serializers.IntegerField(min_value=1)
    monto = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
    metodo = serializers.ChoiceField(choices=MetodoPago.choices)


class PagoSerializer(serializers.ModelSerializer):
    mesa_numero = serializers.IntegerField(source="atencion.mesa.numero", read_only=True)
    atencion_id = serializers.IntegerField(source="atencion.id", read_only=True)
    registrado_por_nombre = serializers.CharField(source="registrado_por.get_full_name", read_only=True)

    class Meta:
        model = Pago
        fields = (
            "id", "caja", "atencion_id", "mesa_numero", "monto", "metodo", "estado",
            "registrado_por", "registrado_por_nombre", "registrado_en", "anulado_por",
            "anulado_en", "motivo_anulacion",
        )
        read_only_fields = fields


class AnularPagoSerializer(serializers.Serializer):
    motivo = serializers.CharField(max_length=500, allow_blank=False)


class SaldoAtencionSerializer(serializers.Serializer):
    atencion_id = serializers.IntegerField()
    mesa_numero = serializers.IntegerField()
    estado = serializers.CharField()
    total_consumo = serializers.DecimalField(max_digits=12, decimal_places=2)
    total_pagado = serializers.DecimalField(max_digits=12, decimal_places=2)
    saldo_pendiente = serializers.DecimalField(max_digits=12, decimal_places=2)
