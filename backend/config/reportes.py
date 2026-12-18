"""Reportes operativos y financieros calculados directamente desde PostgreSQL."""

from datetime import datetime, time, timedelta
from decimal import Decimal

from django.db.models import Count, DecimalField, F, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from caja.models import Caja, EstadoCaja, EstadoPago, Pago
from comandas.models import Comanda
from pedidos.models import EstadoPedido, LineaPedido, Pedido
from usuarios.models import CodigoRol

REPORT_ROLES = {
    CodigoRol.SUPERVISOR,
    CodigoRol.CAJERO,
}


class ResumenReportesView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request):
        user = request.user
        if not user.is_superuser:
            roles = set(user.roles_asignados.filter(activo=True).values_list("rol__codigo", flat=True))
            if not (roles & REPORT_ROLES):
                return Response({"detail": "No tienes permiso para consultar reportes."}, status=403)

        tz = timezone.get_current_timezone()
        hoy = timezone.localdate()
        desde_str = request.query_params.get("desde")
        hasta_str = request.query_params.get("hasta")
        try:
            desde_date = datetime.strptime(desde_str, "%Y-%m-%d").date() if desde_str else hoy
            hasta_date = datetime.strptime(hasta_str, "%Y-%m-%d").date() if hasta_str else hoy
        except ValueError:
            return Response({"detail": "Formato de fecha inválido; usa YYYY-MM-DD."}, status=400)

        inicio = timezone.make_aware(datetime.combine(desde_date, time.min), tz)
        fin = timezone.make_aware(datetime.combine(hasta_date + timedelta(days=1), time.min), tz)

        pagos_qs = Pago.objects.filter(
            estado=EstadoPago.REGISTRADO,
            registrado_en__gte=inicio,
            registrado_en__lt=fin,
        )
        total_recaudado = pagos_qs.aggregate(
            total=Coalesce(Sum("monto"), Decimal("0.00"), output_field=DecimalField(max_digits=12, decimal_places=2))
        )["total"]
        pagos_por_metodo = list(
            pagos_qs.values("metodo")
            .annotate(
                cantidad=Count("id"),
                total=Coalesce(Sum("monto"), Decimal("0.00"), output_field=DecimalField(max_digits=12, decimal_places=2)),
            )
            .order_by("metodo")
        )

        pedidos_qs = Pedido.objects.filter(creado_en__gte=inicio, creado_en__lt=fin)
        pedidos_por_estado = list(
            pedidos_qs.values("estado").annotate(cantidad=Count("id")).order_by("estado")
        )

        top_productos = list(
            LineaPedido.objects.filter(
                vigente=True,
                pedido__creado_en__gte=inicio,
                pedido__creado_en__lt=fin,
            )
            .exclude(pedido__estado__in=(EstadoPedido.ANULADO, EstadoPedido.PENDIENTE_APROBACION))
            .values("nombre_producto")
            .annotate(
                cantidad_vendida=Sum("cantidad"),
                total=Sum(
                    F("cantidad") * (F("precio_unitario") + F("precio_adicional")),
                    output_field=DecimalField(max_digits=12, decimal_places=2),
                ),
            )
            .order_by("-cantidad_vendida", "nombre_producto")[:10]
        )

        comandas_por_estacion = list(
            Comanda.objects.filter(creada_en__gte=inicio, creada_en__lt=fin)
            .values("estacion__codigo", "estado")
            .annotate(cantidad=Count("id"))
            .order_by("estacion__codigo", "estado")
        )

        cajas_cerradas = [
            {
                "id": c.pk,
                "abierta_en": c.abierta_en,
                "cerrada_en": c.cerrada_en,
                "monto_apertura": str(c.monto_apertura),
                "monto_esperado": str(c.monto_cierre_esperado or Decimal("0.00")),
                "monto_declarado": str(c.monto_cierre_declarado or Decimal("0.00")),
                "diferencia": str((c.monto_cierre_declarado or Decimal("0.00")) - (c.monto_cierre_esperado or Decimal("0.00"))),
            }
            for c in Caja.objects.filter(estado=EstadoCaja.CERRADA).order_by("-cerrada_en")[:10]
        ]

        return Response({
            "desde": desde_date.isoformat(),
            "hasta": hasta_date.isoformat(),
            "total_recaudado": str(total_recaudado),
            "cantidad_pagos": pagos_qs.count(),
            "pagos_por_metodo": [
                {"metodo": row["metodo"], "cantidad": row["cantidad"], "total": str(row["total"])}
                for row in pagos_por_metodo
            ],
            "pedidos_por_estado": pedidos_por_estado,
            "top_productos": [
                {"nombre_producto": row["nombre_producto"], "cantidad": row["cantidad_vendida"], "total": str(row["total"])}
                for row in top_productos
            ],
            "comandas_por_estacion": [
                {"estacion": row["estacion__codigo"], "estado": row["estado"], "cantidad": row["cantidad"]}
                for row in comandas_por_estacion
            ],
            "cajas_cerradas": cajas_cerradas,
        })
