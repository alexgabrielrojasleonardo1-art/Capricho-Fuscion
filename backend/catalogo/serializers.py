from rest_framework import serializers

from .models import Categoria, EstacionPreparacion, ModalidadPreparacion, OpcionPersonalizacion, Producto


class OpcionPersonalizacionSerializer(serializers.ModelSerializer):
    class Meta:
        model = OpcionPersonalizacion
        fields = ("id", "nombre", "tipo", "precio_adicional", "habilitada_qr", "activa")
        read_only_fields = ("id",)


class EstacionPreparacionSerializer(serializers.ModelSerializer):
    class Meta:
        model = EstacionPreparacion
        fields = ("id", "codigo", "nombre", "activa")
        read_only_fields = fields


class CategoriaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Categoria
        fields = ("id", "nombre", "descripcion", "activa", "creada_en", "actualizada_en")
        read_only_fields = ("id", "creada_en", "actualizada_en")


class ProductoSerializer(serializers.ModelSerializer):
    categoria_nombre = serializers.CharField(source="categoria.nombre", read_only=True)
    estaciones = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=EstacionPreparacion.objects.filter(activa=True),
        required=False,
    )
    estaciones_detalle = serializers.SlugRelatedField(
        many=True, read_only=True, slug_field="codigo", source="estaciones"
    )
    opciones = OpcionPersonalizacionSerializer(many=True, read_only=True)

    class Meta:
        model = Producto
        fields = (
            "id", "categoria", "categoria_nombre", "nombre", "descripcion",
            "ingredientes", "descripcion_interna", "precio",
            "disponible", "imagen_url", "modalidad_preparacion", "estaciones", "estaciones_detalle",
            "opciones", "creado_en", "actualizado_en",
        )
        read_only_fields = ("id", "categoria_nombre", "imagen_url", "opciones", "creado_en", "actualizado_en")

    def validate_categoria(self, categoria):
        if not categoria.activa:
            raise serializers.ValidationError("No se pueden asignar productos a una categoría inactiva.")
        return categoria

    def validate(self, attrs):
        modalidad = attrs.get(
            "modalidad_preparacion",
            getattr(self.instance, "modalidad_preparacion", None),
        )
        estaciones = attrs.get(
            "estaciones",
            list(self.instance.estaciones.all()) if self.instance else [],
        )
        if modalidad is None:
            raise serializers.ValidationError({
                "modalidad_preparacion": "Configura si el producto requiere preparación antes de publicarlo."
            })
        if modalidad == ModalidadPreparacion.SIN_PREPARACION and estaciones:
            raise serializers.ValidationError({
                "estaciones": "Un producto sin preparación no puede asignarse a estaciones."
            })
        if modalidad == ModalidadPreparacion.POR_ESTACION and not estaciones:
            raise serializers.ValidationError({
                "estaciones": "Asigna al menos una estación de preparación."
            })
        return attrs
