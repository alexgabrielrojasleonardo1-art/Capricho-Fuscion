"""Mesas y atenciones presenciales del restaurante."""

import uuid

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class EstadoMesa(models.TextChoices):
    DISPONIBLE = "DISPONIBLE", "Disponible"
    OCUPADA = "OCUPADA", "Ocupada"
    RESERVADA = "RESERVADA", "Reservada"
    LIMPIEZA = "LIMPIEZA", "Limpieza"
    FUERA_SERVICIO = "FUERA_SERVICIO", "Fuera de servicio"


class EstadoAtencion(models.TextChoices):
    ABIERTA = "ABIERTA", "Abierta"
    PENDIENTE_PAGO = "PENDIENTE_PAGO", "Pendiente de pago"
    PAGADA = "PAGADA", "Pagada"
    CERRADA = "CERRADA", "Cerrada"
    ANULADA = "ANULADA", "Anulada"


class NoDeleteQuerySet(models.QuerySet):
    def delete(self):
        raise PermissionDenied("Los registros operativos se conservan; usa una baja lógica.")


class Mesa(models.Model):
    numero = models.PositiveSmallIntegerField(unique=True, validators=[MinValueValidator(1)])
    capacidad = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    estado = models.CharField(max_length=20, choices=EstadoMesa.choices, default=EstadoMesa.DISPONIBLE)
    mozo_asignado = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="mesas_asignadas",
    )
    qr_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    creada_en = models.DateTimeField(auto_now_add=True)
    actualizada_en = models.DateTimeField(auto_now=True)

    objects = models.Manager.from_queryset(NoDeleteQuerySet)()

    class Meta:
        ordering = ("numero",)
        verbose_name = "mesa"
        verbose_name_plural = "mesas"
        permissions = [
            ("change_mesa_state", "Puede cambiar el estado operativo de una mesa"),
        ]

    def __str__(self):
        return f"Mesa {self.numero}"

    def delete(self, *args, **kwargs):
        raise PermissionDenied("Las mesas no se eliminan físicamente; usa FUERA_SERVICIO.")


class Atencion(models.Model):
    mesa = models.ForeignKey(Mesa, on_delete=models.PROTECT, related_name="atenciones")
    mozo = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="atenciones_asignadas",
    )
    iniciada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="atenciones_iniciadas",
    )
    estado = models.CharField(max_length=20, choices=EstadoAtencion.choices, default=EstadoAtencion.ABIERTA)
    iniciada_en = models.DateTimeField(auto_now_add=True)
    finalizada_en = models.DateTimeField(null=True, blank=True)

    objects = models.Manager.from_queryset(NoDeleteQuerySet)()

    class Meta:
        ordering = ("-iniciada_en",)
        verbose_name = "atención"
        verbose_name_plural = "atenciones"
        constraints = [
            models.UniqueConstraint(
                fields=("mesa",),
                condition=Q(estado__in=(
                    EstadoAtencion.ABIERTA,
                    EstadoAtencion.PENDIENTE_PAGO,
                    EstadoAtencion.PAGADA,
                )),
                name="uniq_atencion_activa_por_mesa",
            ),
        ]
        permissions = [
            ("start_assigned_attention", "Puede iniciar atenciones en mesas dentro de su alcance"),
            ("cancel_attention", "Puede anular atenciones sin pedidos ni pagos"),
        ]

    def __str__(self):
        return f"Atención {self.pk} — {self.mesa} ({self.estado})"

    def delete(self, *args, **kwargs):
        raise PermissionDenied("Las atenciones no se eliminan físicamente; deben cerrarse o anularse.")
