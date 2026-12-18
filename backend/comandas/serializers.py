from rest_framework import serializers

from .models import Comanda, ComandaItem


class ComandaItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = ComandaItem
        fields = ("id", "linea_pedido", "nombre_producto", "cantidad", "modificaciones", "observacion", "creada_en")
        read_only_fields = fields


class ComandaSerializer(serializers.ModelSerializer):
    items = ComandaItemSerializer(many=True, read_only=True)
    estacion_codigo = serializers.CharField(source="estacion.codigo", read_only=True)
    pedido_estado = serializers.CharField(source="pedido.estado", read_only=True)
    mesa_numero = serializers.IntegerField(source="pedido.atencion.mesa.numero", read_only=True)

    class Meta:
        model = Comanda
        fields = (
            "id", "pedido", "pedido_estado", "mesa_numero", "estacion", "estacion_codigo",
            "estado", "items", "creada_en", "actualizada_en", "lista_en", "entregada_en", "anulada_en",
        )
        read_only_fields = fields


class AvanzarComandaSerializer(serializers.Serializer):
    estado = serializers.ChoiceField(choices=("EN_PREPARACION", "LISTA"))
