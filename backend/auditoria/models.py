"""Registro append-only de operaciones funcionales relevantes."""

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import models


class EventoAuditoriaQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise PermissionDenied("Los eventos de auditoría son inmutables.")

    def delete(self):
        raise PermissionDenied("Los eventos de auditoría se conservan.")


class EventoAuditoria(models.Model):
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="eventos_auditoria",
    )
    entidad = models.CharField(max_length=80)
    objeto_id = models.CharField(max_length=64)
    accion = models.CharField(max_length=80)
    antes = models.JSONField(default=dict, blank=True)
    despues = models.JSONField(default=dict, blank=True)
    ocurrido_en = models.DateTimeField(auto_now_add=True, db_index=True)

    objects = models.Manager.from_queryset(EventoAuditoriaQuerySet)()

    class Meta:
        ordering = ("-ocurrido_en", "-pk")
        verbose_name = "evento de auditoría"
        verbose_name_plural = "eventos de auditoría"

    def __str__(self):
        return f"{self.entidad}:{self.objeto_id} {self.accion}"

    def save(self, *args, **kwargs):
        if self.pk and type(self).objects.filter(pk=self.pk).exists():
            raise PermissionDenied("Los eventos de auditoría son inmutables.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionDenied("Los eventos de auditoría se conservan.")
