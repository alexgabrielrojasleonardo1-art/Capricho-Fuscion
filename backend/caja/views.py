import uuid

from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from operacion.models import Atencion

from .models import Caja, Pago
from .permissions import CajaPermissions
from .serializers import (
    AbrirCajaSerializer, AnularPagoSerializer, CajaSerializer, CerrarCajaSerializer,
    PagoCreateSerializer, PagoSerializer, SaldoAtencionSerializer,
)
from .services import (
    anular_pago, abrir_caja, cerrar_atencion_caja, cerrar_caja, registrar_pago, saldo_atencion,
)


class CajaViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Caja.objects.select_related("abierta_por", "cerrada_por").all()
    serializer_class = CajaSerializer
    permission_classes = (IsAuthenticated, CajaPermissions)
    role_action_permissions = {
        "abrir": "caja.add_caja", "cerrar": "caja.manage_caja", "actual": "caja.view_caja",
    }

    @action(detail=False, methods=("post",), url_path="abrir")
    def abrir(self, request):
        serializer = AbrirCajaSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        caja = abrir_caja(actor=request.user, monto_apertura=serializer.validated_data["monto_apertura"])
        return Response(CajaSerializer(caja).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=("post",), url_path="cerrar")
    def cerrar(self, request, pk=None):
        serializer = CerrarCajaSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        caja = cerrar_caja(
            actor=request.user, caja_id=pk, monto_declarado=serializer.validated_data["monto_declarado"]
        )
        return Response(CajaSerializer(caja).data)

    @action(detail=False, methods=("get",), url_path="actual")
    def actual(self, request):
        caja = Caja.objects.filter(estado="ABIERTA").first()
        if caja is None:
            return Response({"detail": "No hay una caja abierta."}, status=status.HTTP_404_NOT_FOUND)
        return Response(CajaSerializer(caja).data)


class PagoViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Pago.objects.select_related("caja", "atencion__mesa", "registrado_por", "anulado_por").all()
    serializer_class = PagoSerializer
    permission_classes = (IsAuthenticated, CajaPermissions)
    role_action_permissions = {
        "create": "caja.add_pago",
        "anular": "caja.cancel_pago",
        "saldo_atencion": "caja.view_pago",
        "atenciones_abiertas": "caja.view_pago",
        "cerrar_atencion": "caja.manage_caja",
    }

    def get_queryset(self):
        queryset = super().get_queryset()
        atencion = self.request.query_params.get("atencion")
        return queryset.filter(atencion_id=atencion) if atencion else queryset

    def get_serializer_class(self):
        if self.action == "create":
            return PagoCreateSerializer
        if self.action == "anular":
            return AnularPagoSerializer
        return PagoSerializer

    def create(self, request, *args, **kwargs):
        serializer = PagoCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            key = uuid.UUID(request.headers.get("Idempotency-Key", ""))
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValidationError({"Idempotency-Key": "Envía una clave UUID válida para evitar pagos duplicados."}) from exc
        data = serializer.validated_data
        pago, created = registrar_pago(
            actor=request.user, atencion_id=data["atencion"], monto=data["monto"],
            metodo=data["metodo"], clave_idempotencia=key,
        )
        payload = {"pago": PagoSerializer(pago).data, **self._saldo_payload(pago.atencion_id)}
        return Response(payload, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    @action(detail=True, methods=("post",), url_path="anular")
    def anular(self, request, pk=None):
        serializer = AnularPagoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        pago = anular_pago(actor=request.user, pago_id=pk, motivo=serializer.validated_data["motivo"])
        return Response({"pago": PagoSerializer(pago).data, **self._saldo_payload(pago.atencion_id)})

    @staticmethod
    def _saldo_payload(atencion_id):
        info = saldo_atencion(atencion_id)
        data = {
            "atencion_id": info["atencion"].pk,
            "mesa_numero": info["atencion"].mesa.numero,
            "estado": info["atencion"].estado,
            "total_consumo": info["total_consumo"],
            "total_pagado": info["total_pagado"],
            "saldo_pendiente": info["saldo_pendiente"],
        }
        return SaldoAtencionSerializer(data).data

    @action(detail=False, methods=("get",), url_path="saldo-atencion")
    def saldo_atencion(self, request):
        atencion_id = request.query_params.get("atencion_id")
        if not atencion_id:
            raise ValidationError({"atencion_id": "Indica la atención que deseas consultar."})
        info = saldo_atencion(atencion_id)
        data = {
            "atencion_id": info["atencion"].pk, "mesa_numero": info["atencion"].mesa.numero,
            "estado": info["atencion"].estado, "total_consumo": info["total_consumo"],
            "total_pagado": info["total_pagado"], "saldo_pendiente": info["saldo_pendiente"],
        }
        return Response(SaldoAtencionSerializer(data).data)

    @action(detail=False, methods=("get",), url_path="atenciones-abiertas")
    def atenciones_abiertas(self, request):
        atenciones = Atencion.objects.filter(estado__in=("ABIERTA", "PENDIENTE_PAGO", "PAGADA")).select_related(
            "mesa", "mozo"
        ).order_by("mesa__numero")
        return Response([
            {
                "atencion_id": info["atencion"].pk,
                "mesa_numero": info["atencion"].mesa.numero,
                "mozo_nombre": info["atencion"].mozo.get_full_name() or info["atencion"].mozo.get_username(),
                "estado": info["atencion"].estado,
                "total_consumo": str(info["total_consumo"]),
                "total_pagado": str(info["total_pagado"]),
                "saldo_pendiente": str(info["saldo_pendiente"]),
            }
            for atencion in atenciones
            for info in (saldo_atencion(atencion.pk),)
        ])

    @action(detail=False, methods=("post",), url_path="cerrar-atencion")
    def cerrar_atencion(self, request):
        atencion_id = request.data.get("atencion_id")
        if not atencion_id:
            raise ValidationError({"atencion_id": "Indica la atención que deseas cerrar."})
        atencion = get_object_or_404(Atencion.objects.select_related("mesa"), pk=atencion_id)
        cerrada = cerrar_atencion_caja(actor=request.user, atencion_id=atencion.pk)
        return Response({"atencion_id": cerrada.pk, "estado": cerrada.estado, "mesa_numero": atencion.mesa.numero})
