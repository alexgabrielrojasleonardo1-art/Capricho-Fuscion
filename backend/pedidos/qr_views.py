import uuid

from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from catalogo.models import Categoria
from operacion.models import Mesa

from .models import Pedido
from .serializers import LineaPedidoInputSerializer
from .services import crear_pedido_qr


class QROrderInputSerializer(serializers.Serializer):
    lineas = LineaPedidoInputSerializer(many=True, allow_empty=False)
    observacion = serializers.CharField(max_length=500, required=False, allow_blank=True)


QRMenuProductSchema = inline_serializer(name="QRMenuProduct", fields={
    "id": serializers.IntegerField(), "nombre": serializers.CharField(),
    "descripcion": serializers.CharField(), "ingredientes": serializers.CharField(),
    "precio": serializers.DecimalField(max_digits=10, decimal_places=2),
    "imagen_url": serializers.CharField(),
    "modalidad_preparacion": serializers.CharField(allow_null=True),
    "opciones": serializers.ListField(child=inline_serializer(name="QRMenuOption", fields={
        "id": serializers.IntegerField(), "nombre": serializers.CharField(),
        "tipo": serializers.CharField(), "precio_adicional": serializers.DecimalField(max_digits=10, decimal_places=2),
    })),
})
QRMenuSchema = inline_serializer(name="QRMenu", fields={
    "mesa": inline_serializer(name="QRMenuTable", fields={
        "numero": serializers.IntegerField(), "token": serializers.UUIDField(),
    }),
    "categorias": serializers.ListField(child=inline_serializer(name="QRMenuCategory", fields={
        "id": serializers.IntegerField(), "nombre": serializers.CharField(),
        "productos": serializers.ListField(child=QRMenuProductSchema),
    })),
})
QRSubmittedSchema = inline_serializer(name="QRSubmittedOrder", fields={
    "id": serializers.IntegerField(), "estado": serializers.CharField(),
    "total": serializers.DecimalField(max_digits=12, decimal_places=2),
    "token_seguimiento": serializers.UUIDField(), "creado_en": serializers.DateTimeField(),
})
QRTrackingSchema = inline_serializer(name="QROrderTracking", fields={
    "id": serializers.IntegerField(), "estado": serializers.CharField(), "mesa": serializers.IntegerField(),
    "total": serializers.DecimalField(max_digits=12, decimal_places=2),
    "creado_en": serializers.DateTimeField(), "actualizado_en": serializers.DateTimeField(),
    "lineas": serializers.ListField(child=inline_serializer(name="QRTrackingLine", fields={
        "producto": serializers.CharField(), "cantidad": serializers.IntegerField(),
        "observacion": serializers.CharField(),
    })),
})


class QRMenuView(APIView):
    permission_classes = (AllowAny,)
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "qr_menu"

    @extend_schema(responses=QRMenuSchema)
    def get(self, request, mesa_token):
        mesa = get_object_or_404(Mesa, qr_token=mesa_token)
        categories = Categoria.objects.filter(activa=True, productos__disponible=True).distinct().order_by("nombre")
        return Response({
            "mesa": {"numero": mesa.numero, "token": str(mesa.qr_token)},
            "categorias": [{
                "id": category.pk,
                "nombre": category.nombre,
                "productos": [{
                    "id": product.pk,
                    "nombre": product.nombre,
                    "descripcion": product.descripcion,
                    "ingredientes": product.ingredientes,
                    "precio": str(product.precio),
                    "imagen_url": product.imagen_url,
                    "modalidad_preparacion": product.modalidad_preparacion,
                    "opciones": [{
                        "id": op.pk,
                        "nombre": op.nombre,
                        "tipo": op.tipo,
                        "precio_adicional": str(op.precio_adicional),
                    } for op in product.opciones.filter(activa=True, habilitada_qr=True)],
                } for product in category.productos.filter(disponible=True).exclude(
                    modalidad_preparacion__isnull=True
                ).order_by("nombre")],
            } for category in categories],
        })


class QRCreateOrderView(APIView):
    permission_classes = (AllowAny,)
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "qr_order"

    @extend_schema(request=QROrderInputSerializer, responses={201: QRSubmittedSchema, 200: QRSubmittedSchema})
    def post(self, request, mesa_token):
        mesa = get_object_or_404(Mesa, qr_token=mesa_token)
        serializer = QROrderInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            key = uuid.UUID(request.headers.get("Idempotency-Key", ""))
        except (ValueError, TypeError, AttributeError) as exc:
            raise serializers.ValidationError({
                "Idempotency-Key": "Envía una clave UUID válida para evitar pedidos duplicados."
            }) from exc
        pedido, created = crear_pedido_qr(
            mesa_token=mesa.qr_token,
            lineas=serializer.validated_data["lineas"],
            observacion=serializer.validated_data.get("observacion", ""),
            clave_idempotencia=key,
        )
        return Response({
            "id": pedido.pk,
            "estado": pedido.estado,
            "total": str(pedido.total),
            "token_seguimiento": str(pedido.token_seguimiento),
            "creado_en": pedido.creado_en,
        }, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class QROrderTrackingView(APIView):
    permission_classes = (AllowAny,)
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "qr_tracking"

    @extend_schema(responses=QRTrackingSchema)
    def get(self, request, tracking_token):
        pedido = get_object_or_404(
            Pedido.objects.select_related("atencion__mesa").prefetch_related("lineas"),
            token_seguimiento=tracking_token,
            origen="QR",
        )
        return Response({
            "id": pedido.pk,
            "estado": pedido.estado,
            "mesa": pedido.atencion.mesa.numero,
            "total": str(pedido.total),
            "creado_en": pedido.creado_en,
            "actualizado_en": pedido.actualizado_en,
            "lineas": [{
                "producto": line.nombre_producto,
                "cantidad": line.cantidad,
                "observacion": line.observacion,
            } for line in pedido.lineas.filter(vigente=True)],
        })
