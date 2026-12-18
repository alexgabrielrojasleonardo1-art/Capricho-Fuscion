import uuid

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from usuarios.permissions import ScopedRoleQuerysetMixin

from .models import Pedido
from .permissions import PedidoPermissions
from .serializers import (
    AnularPedidoSerializer,
    ModificarPedidoSerializer,
    PedidoCreateSerializer,
    PedidoSerializer,
)
from .services import (
    aprobar_pedido_qr,
    anular_pedido,
    crear_pedido,
    entregar_pedido_sin_preparacion,
    modificar_pedido,
)


class PedidoViewSet(ScopedRoleQuerysetMixin, viewsets.ModelViewSet):
    queryset = Pedido.objects.select_related("atencion", "atencion__mesa", "atencion__mozo", "creado_por").prefetch_related("lineas")
    serializer_class = PedidoSerializer
    permission_classes = (IsAuthenticated, PedidoPermissions)
    http_method_names = ("get", "post", "patch", "head", "options")
    role_action_permissions = {
        "anular": "pedidos.cancel_pedido",
        "entregar": "pedidos.deliver_pedido",
        "aprobar": "pedidos.approve_qr_pedido",
    }

    def get_serializer_class(self):
        return {
            "create": PedidoCreateSerializer,
            "partial_update": ModificarPedidoSerializer,
            "anular": AnularPedidoSerializer,
        }.get(self.action, PedidoSerializer)

    def role_queryset_scope(self, user, queryset):
        return queryset.filter(atencion__mozo=user)

    def role_object_scope(self, user, obj):
        return obj.atencion.mozo_id == user.pk

    def role_create_scope(self, user, data):
        try:
            return PedidoCreateSerializer().fields["atencion"].queryset.filter(
                pk=data.get("atencion"), mozo=user, estado="ABIERTA"
            ).exists()
        except (TypeError, ValueError):
            return False

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        raw_key = request.headers.get("Idempotency-Key")
        try:
            key = uuid.UUID(raw_key) if raw_key else None
        except (ValueError, AttributeError):
            key = None
        if key is None:
            raise ValidationError({"Idempotency-Key": "Envía una clave UUID válida para evitar pedidos duplicados."})
        data = serializer.validated_data
        pedido, creado = crear_pedido(
            actor=request.user,
            atencion_id=data["atencion"].pk,
            lineas=data["lineas"],
            observacion=data.get("observacion", ""),
            clave_idempotencia=key,
        )
        headers = self.get_success_headers(PedidoSerializer(pedido, context=self.get_serializer_context()).data)
        return Response(
            PedidoSerializer(pedido, context=self.get_serializer_context()).data,
            status=status.HTTP_201_CREATED if creado else status.HTTP_200_OK,
            headers=headers,
        )

    def partial_update(self, request, *args, **kwargs):
        pedido = self.get_object()
        serializer = self.get_serializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        actualizado = modificar_pedido(actor=request.user, pedido_id=pedido.pk, datos=serializer.validated_data)
        return Response(PedidoSerializer(actualizado, context=self.get_serializer_context()).data)

    @action(detail=True, methods=("post",), url_path="entregar")
    def entregar(self, request, pk=None):
        pedido = self.get_object()
        actualizado = entregar_pedido_sin_preparacion(actor=request.user, pedido_id=pedido.pk)
        return Response(PedidoSerializer(actualizado, context=self.get_serializer_context()).data)

    @action(detail=True, methods=("post",), url_path="aprobar")
    def aprobar(self, request, pk=None):
        actualizado = aprobar_pedido_qr(actor=request.user, pedido_id=pk)
        return Response(PedidoSerializer(actualizado, context=self.get_serializer_context()).data)

    @action(detail=True, methods=("post",), url_path="anular")
    def anular(self, request, pk=None):
        pedido = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        anulado = anular_pedido(actor=request.user, pedido_id=pedido.pk, motivo=serializer.validated_data["motivo"])
        return Response(PedidoSerializer(anulado, context=self.get_serializer_context()).data)

