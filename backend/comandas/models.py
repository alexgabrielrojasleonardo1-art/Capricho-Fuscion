"""Comandas agrupadas por estación de preparación, ligadas al pedido original."""

from django.core.exceptions import PermissionDenied
from django.db import models

from catalogo.models import EstacionPreparacion
from pedidos.models import Pedido, LineaPedido


class EstadoComanda(models.TextChoices):
    PENDIENTE = "PENDIENTE", "Pendiente"
    EN_PREPARACION = "EN_PREPARACION", "En preparación"
    LISTA = "LISTA", "Lista"
    ENTREGADA = "ENTREGADA", "Entregada"
    ANULADA = "ANULADA", "Anulada"


class NoDeleteQuerySet(models.QuerySet):
    def delete(self):
        raise PermissionDenied("Las comandas y su historial no se eliminan físicamente.")


class Comanda(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.PROTECT, related_name="comandas")
    estacion = models.ForeignKey(EstacionPreparacion, on_delete=models.PROTECT, related_name="comandas")
    estado = models.CharField(max_length=20, choices=EstadoComanda.choices, default=EstadoComanda.PENDIENTE)
    creada_en = models.DateTimeField(auto_now_add=True)
    actualizada_en = models.DateTimeField(auto_now=True)
    lista_en = models.DateTimeField(null=True, blank=True)
    entregada_en = models.DateTimeField(null=True, blank=True)
    anulada_en = models.DateTimeField(null=True, blank=True)

    objects = models.Manager.from_queryset(NoDeleteQuerySet)()

    class Meta:
        ordering = ("creada_en", "pk")
        constraints = [
            models.UniqueConstraint(fields=("pedido", "estacion"), name="uniq_comanda_pedido_estacion"),
        ]
        permissions = [
            ("advance_comanda", "Puede avanzar la preparación de comandas de su estación"),
            ("deliver_comanda", "Puede confirmar la entrega de una comanda de su atención"),
        ]

    def __str__(self):
        return f"Comanda {self.pk} — {self.estacion.codigo} — {self.estado}"

    def delete(self, *args, **kwargs):
        raise PermissionDenied("Las comandas se conservan y se anulan con su pedido.")


class ComandaItem(models.Model):
    comanda = models.ForeignKey(Comanda, on_delete=models.PROTECT, related_name="items")
    linea_pedido = models.ForeignKey(LineaPedido, on_delete=models.PROTECT, related_name="items_comanda")
    nombre_producto = models.CharField(max_length=150)
    cantidad = models.PositiveIntegerField()
    modificaciones = models.JSONField(default=list, blank=True)
    observacion = models.CharField(max_length=500, blank=True)
    creada_en = models.DateTimeField(auto_now_add=True)

    objects = models.Manager.from_queryset(NoDeleteQuerySet)()

    class Meta:
        ordering = ("pk",)
        constraints = [
            models.UniqueConstraint(fields=("linea_pedido",), name="uniq_linea_en_comanda"),
            models.CheckConstraint(condition=models.Q(cantidad__gt=0), name="comanda_item_cantidad_positiva"),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionDenied("Los detalles históricos de comandas no se eliminan.")
