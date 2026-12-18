from rest_framework import serializers

from .models import Atencion, Mesa


class MesaSerializer(serializers.ModelSerializer):
    mozo_asignado_nombre = serializers.CharField(
        source="mozo_asignado.get_full_name", read_only=True, allow_null=True
    )

    class Meta:
        model = Mesa
        fields = (
            "id", "numero", "capacidad", "estado", "mozo_asignado",
            "mozo_asignado_nombre", "qr_token", "creada_en", "actualizada_en",
        )
        read_only_fields = ("id", "estado", "mozo_asignado", "mozo_asignado_nombre", "qr_token", "creada_en", "actualizada_en")

    def validate_capacidad(self, value):
        if value < 1:
            raise serializers.ValidationError("La capacidad debe ser mayor que cero.")
        return value


class AtencionSerializer(serializers.ModelSerializer):
    mesa_numero = serializers.IntegerField(source="mesa.numero", read_only=True)
    mozo_nombre = serializers.CharField(source="mozo.get_full_name", read_only=True)

    class Meta:
        model = Atencion
        fields = (
            "id", "mesa", "mesa_numero", "mozo", "mozo_nombre", "iniciada_por",
            "estado", "iniciada_en", "finalizada_en",
        )
        read_only_fields = fields


class AsignarMozoSerializer(serializers.Serializer):
    mozo_id = serializers.IntegerField(min_value=1)


class CambiarEstadoMesaSerializer(serializers.Serializer):
    estado = serializers.ChoiceField(choices=(
        "DISPONIBLE", "RESERVADA", "LIMPIEZA", "FUERA_SERVICIO",
    ))
