"""Pedidos presenciales; el flujo QR se habilita cuando exista su token público."""

from decimal import Decimal
import uuid

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.validators import MinValueValidator
from django.db import models

from catalogo.models import Producto
from operacion.models import Atencion


class EstadoPedido(models.TextChoices):
    PENDIENTE_APROBACION = "PENDIENTE_APROBACION", "Pendiente de aprobación"
    CONFIRMADO = "CONFIRMADO", "Confirmado"
    EN_PREPARACION = "EN_PREPARACION", "En preparación"
    PARCIALMENTE_LISTO = "PARCIALMENTE_LISTO", "Parcialmente listo"
    LISTO = "LISTO", "Listo"
    ENTREGADO = "ENTREGADO", "Entregado"
    ANULADO = "ANULADO", "Anulado"


class OrigenPedido(models.TextChoices):
    PRESENCIAL = "PRESENCIAL", "Presencial"
    QR = "QR", "Carta QR"


class PedidoQuerySet(models.QuerySet):
    def delete(self):
        raise PermissionDenied("Los pedidos se anulan; su historial no se elimina.")


class Pedido(models.Model):
    atencion = models.ForeignKey(Atencion, on_delete=models.PROTECT, related_name="pedidos")
    origen = models.CharField(max_length=12, choices=OrigenPedido.choices, default=OrigenPedido.PRESENCIAL)
    estado = models.CharField(max_length=24, choices=EstadoPedido.choices, default=EstadoPedido.CONFIRMADO)
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="pedidos_creados",
        null=True, blank=True,
    )
    clave_idempotencia = models.UUIDField(unique=True)
    token_seguimiento = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    huella_solicitud = models.CharField(max_length=64)
    observacion = models.CharField(max_length=500, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)
    entregado_en = models.DateTimeField(null=True, blank=True)
    anulado_en = models.DateTimeField(null=True, blank=True)
    anulado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT,
        related_name="pedidos_anulados",
    )
    motivo_anulacion = models.CharField(max_length=500, blank=True)

    objects = models.Manager.from_queryset(PedidoQuerySet)()

    class Meta:
        ordering = ("-creado_en", "-pk")
        permissions = [
            ("cancel_pedido", "Puede anular pedidos antes de su preparación"),
            ("approve_qr_pedido", "Puede aprobar pedidos recibidos por carta QR"),
            ("deliver_pedido", "Puede confirmar la entrega de pedidos listos sin preparación"),
        ]

    def __str__(self):
        return f"Pedido {self.pk} ({self.estado})"

    @property
    def total(self):
        return sum((linea.total for linea in self.lineas.filter(vigente=True)), Decimal("0.00"))

    def delete(self, *args, **kwargs):
        raise PermissionDenied("Los pedidos se anulan; su historial no se elimina.")


class LineaPedidoQuerySet(models.QuerySet):
    def delete(self):
        raise PermissionDenied("Las líneas históricas se conservan junto con el pedido.")


class LineaPedido(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.PROTECT, related_name="lineas")
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT, related_name="lineas_pedido")
    nombre_producto = models.CharField(max_length=150)
    cantidad = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    precio_unitario = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    precio_adicional = models.DecimalField(max_digits=10, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    modificaciones = models.JSONField(default=list, blank=True)
    observacion = models.CharField(max_length=500, blank=True)
    vigente = models.BooleanField(default=True)
    creada_en = models.DateTimeField(auto_now_add=True)

    objects = models.Manager.from_queryset(LineaPedidoQuerySet)()

    class Meta:
        ordering = ("pk",)
        constraints = [
            models.CheckConstraint(condition=models.Q(cantidad__gt=0), name="pedido_linea_cantidad_positiva"),
            models.CheckConstraint(condition=models.Q(precio_unitario__gte=0), name="pedido_linea_precio_no_negativo"),
        ]

    @property
    def total(self):
        return self.cantidad * (self.precio_unitario + self.precio_adicional)

    def delete(self, *args, **kwargs):
        raise PermissionDenied("Las líneas históricas se conservan.")
