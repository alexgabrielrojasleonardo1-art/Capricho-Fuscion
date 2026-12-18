import uuid

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class EstadoCaja(models.TextChoices):
    ABIERTA = "ABIERTA", "Abierta"
    CERRADA = "CERRADA", "Cerrada"


class EstadoPago(models.TextChoices):
    REGISTRADO = "REGISTRADO", "Registrado"
    ANULADO = "ANULADO", "Anulado"


class MetodoPago(models.TextChoices):
    EFECTIVO = "EFECTIVO", "Efectivo"
    TARJETA = "TARJETA", "Tarjeta"
    TRANSFERENCIA = "TRANSFERENCIA", "Transferencia"
    BILLETERA_DIGITAL = "BILLETERA_DIGITAL", "Billetera digital"


class NoDeleteQuerySet(models.QuerySet):
    def delete(self):
        raise PermissionDenied("El historial de Caja se conserva; usa una anulación controlada.")


class Caja(models.Model):
    estado = models.CharField(max_length=10, choices=EstadoCaja.choices, default=EstadoCaja.ABIERTA)
    abierta_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="cajas_abiertas")
    abierta_en = models.DateTimeField(auto_now_add=True)
    monto_apertura = models.DecimalField(max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    cerrada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="cajas_cerradas"
    )
    cerrada_en = models.DateTimeField(null=True, blank=True)
    monto_cierre_declarado = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)])
    monto_cierre_esperado = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    objects = models.Manager.from_queryset(NoDeleteQuerySet)()

    class Meta:
        ordering = ("-abierta_en",)
        constraints = [
            models.UniqueConstraint(fields=("estado",), condition=Q(estado=EstadoCaja.ABIERTA), name="uniq_caja_abierta"),
        ]
        permissions = [
            ("manage_caja", "Puede abrir y cerrar la caja y cerrar atenciones pagadas"),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionDenied("Las cajas cerradas se conservan para auditoría.")


class Pago(models.Model):
    caja = models.ForeignKey(Caja, on_delete=models.PROTECT, related_name="pagos")
    atencion = models.ForeignKey("operacion.Atencion", on_delete=models.PROTECT, related_name="pagos")
    monto = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0.01)])
    metodo = models.CharField(max_length=24, choices=MetodoPago.choices)
    estado = models.CharField(max_length=12, choices=EstadoPago.choices, default=EstadoPago.REGISTRADO)
    clave_idempotencia = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    registrado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="pagos_registrados")
    registrado_en = models.DateTimeField(auto_now_add=True)
    anulado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="pagos_anulados"
    )
    anulado_en = models.DateTimeField(null=True, blank=True)
    motivo_anulacion = models.CharField(max_length=500, blank=True)
    objects = models.Manager.from_queryset(NoDeleteQuerySet)()

    class Meta:
        ordering = ("-registrado_en",)
        permissions = [
            ("cancel_pago", "Puede anular pagos bajo control de Caja"),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionDenied("Los pagos se anulan conservando su historial.")
