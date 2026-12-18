from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field

from catalogo.models import Producto
from operacion.models import Atencion

from .models import LineaPedido, Pedido


class LineaPedidoInputSerializer(serializers.Serializer):
    producto = serializers.PrimaryKeyRelatedField(queryset=Producto.objects.all())
    cantidad = serializers.IntegerField(min_value=1)
    observacion = serializers.CharField(max_length=500, required=False, allow_blank=True)
    opciones_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1), required=False, default=list
    )


class PedidoCreateSerializer(serializers.Serializer):
    atencion = serializers.PrimaryKeyRelatedField(queryset=Atencion.objects.select_related("mesa", "mozo"))
    lineas = LineaPedidoInputSerializer(many=True, allow_empty=False)
    observacion = serializers.CharField(max_length=500, required=False, allow_blank=True)


class LineaPedidoSerializer(serializers.ModelSerializer):
    total = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = LineaPedido
        fields = (
            "id", "producto", "nombre_producto", "cantidad",
            "precio_unitario", "precio_adicional", "modificaciones", "observacion", "total",
        )
        read_only_fields = fields


class PedidoSerializer(serializers.ModelSerializer):
    lineas = serializers.SerializerMethodField()
    total = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    mesa_numero = serializers.IntegerField(source="atencion.mesa.numero", read_only=True)

    class Meta:
        model = Pedido
        fields = (
            "id", "atencion", "mesa_numero", "origen", "estado", "creado_por", "observacion",
            "lineas", "total", "creado_en", "actualizado_en", "anulado_en", "motivo_anulacion",
            "entregado_en",
        )
        read_only_fields = fields

    @extend_schema_field(LineaPedidoSerializer(many=True))
    def get_lineas(self, pedido):
        return LineaPedidoSerializer(pedido.lineas.filter(vigente=True), many=True).data


class ModificarPedidoSerializer(serializers.Serializer):
    observacion = serializers.CharField(max_length=500, required=False, allow_blank=True)
    lineas = LineaPedidoInputSerializer(many=True, allow_empty=False, required=False)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("Indica al menos un dato para modificar.")
        return attrs


class AnularPedidoSerializer(serializers.Serializer):
    motivo = serializers.CharField(max_length=500, required=True, allow_blank=False)
