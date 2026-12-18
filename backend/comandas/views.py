from django.db.models import Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from usuarios.models import CodigoRol
from usuarios.permissions import ScopedRoleQuerysetMixin

from .models import Comanda
from .permissions import ComandaPermissions
from .serializers import AvanzarComandaSerializer, ComandaSerializer
from .services import avanzar_comanda, entregar_comanda


class ComandaViewSet(ScopedRoleQuerysetMixin, viewsets.ReadOnlyModelViewSet):
    queryset = Comanda.objects.select_related(
        "pedido", "pedido__atencion", "pedido__atencion__mesa", "estacion"
    ).prefetch_related("items")
    serializer_class = ComandaSerializer
    permission_classes = (IsAuthenticated, ComandaPermissions)
    role_action_permissions = {
        "avanzar": "comandas.advance_comanda",
        "entregar": "comandas.deliver_comanda",
    }

    @staticmethod
    def _roles(user):
        return set(user.roles_asignados.filter(activo=True).values_list("rol__codigo", flat=True))

    def role_queryset_scope(self, user, queryset):
        roles = self._roles(user)
        if roles & {CodigoRol.PROPIETARIO, CodigoRol.GERENTE, CodigoRol.SUPERVISOR}:
            return queryset
        scope = Q(pk__in=[])
        if CodigoRol.MOZO in roles:
            scope |= Q(pedido__atencion__mozo=user)
        station_codes = {
            role.upper() for role in roles if role in {CodigoRol.COCINA, CodigoRol.BARRA}
        }
        if station_codes:
            scope |= Q(estacion__codigo__in=station_codes)
        return queryset.filter(scope)

    def role_object_scope(self, user, obj):
        roles = self._roles(user)
        if roles & {CodigoRol.PROPIETARIO, CodigoRol.GERENTE, CodigoRol.SUPERVISOR}:
            return True
        if CodigoRol.MOZO in roles and obj.pedido.atencion.mozo_id == user.pk:
            return True
        station_codes = {role.upper() for role in roles if role in {CodigoRol.COCINA, CodigoRol.BARRA}}
        return obj.estacion.codigo in station_codes

    def role_create_scope(self, user, data):
        return False

    def get_serializer_class(self):
        return AvanzarComandaSerializer if self.action == "avanzar" else ComandaSerializer

    @action(detail=True, methods=("post",), url_path="avanzar")
    def avanzar(self, request, pk=None):
        comanda = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = avanzar_comanda(actor=request.user, comanda_id=comanda.pk, estado=serializer.validated_data["estado"])
        return Response(ComandaSerializer(updated, context=self.get_serializer_context()).data)

    @action(detail=True, methods=("post",), url_path="entregar")
    def entregar(self, request, pk=None):
        comanda = self.get_object()
        updated = entregar_comanda(actor=request.user, comanda_id=comanda.pk)
        return Response(ComandaSerializer(updated, context=self.get_serializer_context()).data)
