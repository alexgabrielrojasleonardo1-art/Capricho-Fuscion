import uuid

from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.decorators import action

from auditoria.services import registrar_evento
from usuarios.models import CodigoRol
from usuarios.permissions import ScopedRoleQuerysetMixin

from .models import Atencion, Mesa
from .permissions import OperacionRolePermissions
from .serializers import (
    AsignarMozoSerializer,
    AtencionSerializer,
    CambiarEstadoMesaSerializer,
    MesaSerializer,
)
from .services import asignar_mozo, anular_atencion, cambiar_estado_mesa, iniciar_atencion


class MesaViewSet(ScopedRoleQuerysetMixin, viewsets.ModelViewSet):
    queryset = Mesa.objects.select_related("mozo_asignado").all()
    serializer_class = MesaSerializer
    permission_classes = (IsAuthenticated, OperacionRolePermissions)
    role_action_permissions = {
        "mozos_disponibles": "operacion.view_mesa",
        "iniciar_atencion": "operacion.start_assigned_attention",
        "asignar_mozo": "operacion.change_mesa",
        "transicionar": "operacion.change_mesa_state",
        "regenerar_qr": "operacion.change_mesa",
    }

    def role_queryset_scope(self, user, queryset):
        return queryset.filter(mozo_asignado=user)

    def role_object_scope(self, user, obj):
        return obj.mozo_asignado_id == user.pk

    def role_create_scope(self, user, data):
        return False

    @action(detail=False, methods=("get",), url_path="mozos-disponibles")
    def mozos_disponibles(self, request):
        User = get_user_model()
        users = User.objects.filter(is_active=True, roles_asignados__activo=True,
                                    roles_asignados__rol__codigo=CodigoRol.MOZO).distinct().order_by("username")
        return Response([{
            "id": user.pk,
            "nombre": user.get_full_name() or user.get_username(),
        } for user in users])

    def perform_create(self, serializer):
        mesa = serializer.save(estado="DISPONIBLE")
        registrar_evento(
            actor=self.request.user, entidad="operacion.Mesa", objeto_id=mesa.pk,
            accion="registrar", despues={"numero": mesa.numero, "capacidad": mesa.capacidad, "estado": mesa.estado},
        )

    def perform_update(self, serializer):
        mesa = self.get_object()
        before = {"numero": mesa.numero, "capacidad": mesa.capacidad}
        mesa = serializer.save()
        registrar_evento(
            actor=self.request.user, entidad="operacion.Mesa", objeto_id=mesa.pk,
            accion="configurar", antes=before, despues={"numero": mesa.numero, "capacidad": mesa.capacidad},
        )

    @action(detail=True, methods=("post",), url_path="asignar-mozo")
    def asignar_mozo(self, request, pk=None):
        serializer = AsignarMozoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        mozo = get_object_or_404(get_user_model(), pk=serializer.validated_data["mozo_id"])
        mesa = asignar_mozo(actor=request.user, mesa_id=pk, mozo=mozo)
        return Response(self.get_serializer(mesa).data)

    @action(detail=True, methods=("post",), url_path="iniciar-atencion")
    def iniciar_atencion(self, request, pk=None):
        atencion = iniciar_atencion(actor=request.user, mesa_id=pk)
        return Response(AtencionSerializer(atencion).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=("post",), url_path="transicionar")
    def transicionar(self, request, pk=None):
        serializer = CambiarEstadoMesaSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        mesa = cambiar_estado_mesa(
            actor=request.user,
            mesa_id=pk,
            estado=serializer.validated_data["estado"],
        )
        return Response(self.get_serializer(mesa).data)

    @action(detail=True, methods=("post",), url_path="regenerar-qr")
    def regenerar_qr(self, request, pk=None):
        mesa = self.get_object()
        mesa.qr_token = uuid.uuid4()
        mesa.save(update_fields=("qr_token", "actualizada_en"))
        registrar_evento(
            actor=request.user,
            entidad="operacion.Mesa",
            objeto_id=mesa.pk,
            accion="regenerar_qr",
            despues={"numero": mesa.numero},
        )
        return Response(self.get_serializer(mesa).data)


class AtencionViewSet(ScopedRoleQuerysetMixin, viewsets.ReadOnlyModelViewSet):
    queryset = Atencion.objects.select_related("mesa", "mozo", "iniciada_por").all()
    serializer_class = AtencionSerializer
    permission_classes = (IsAuthenticated, OperacionRolePermissions)
    role_action_permissions = {"anular": "operacion.cancel_attention"}

    def role_queryset_scope(self, user, queryset):
        return queryset.filter(mozo=user)

    def role_object_scope(self, user, obj):
        return obj.mozo_id == user.pk

    @action(detail=True, methods=("post",), url_path="anular")
    def anular(self, request, pk=None):
        atencion = anular_atencion(actor=request.user, atencion_id=pk)
        return Response(self.get_serializer(atencion).data)
