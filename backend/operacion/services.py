from decimal import Decimal, InvalidOperation

from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from auditoria.services import registrar_evento
from usuarios.models import CodigoRol

from .models import Atencion, EstadoAtencion, EstadoMesa, Mesa


class ConflictError(APIException):
    status_code = 409
    default_detail = "La operación entra en conflicto con el estado actual."
    default_code = "conflict"


ACTIVE_ATTENTION_STATES = (
    EstadoAtencion.ABIERTA,
    EstadoAtencion.PENDIENTE_PAGO,
    EstadoAtencion.PAGADA,
)


def _snapshot_mesa(mesa):
    return {"numero": mesa.numero, "estado": mesa.estado, "mozo_asignado_id": mesa.mozo_asignado_id}


def _snapshot_atencion(atencion):
    return {
        "mesa_id": atencion.mesa_id,
        "mozo_id": atencion.mozo_id,
        "estado": atencion.estado,
        "finalizada_en": atencion.finalizada_en.isoformat() if atencion.finalizada_en else None,
    }


@transaction.atomic
def asignar_mozo(*, actor, mesa_id, mozo):
    mesa = Mesa.objects.select_for_update().get(pk=mesa_id)
    if not mozo.is_active or not mozo.roles_asignados.filter(activo=True, rol__codigo=CodigoRol.MOZO).exists():
        raise ValidationError({"mozo": "Debe seleccionarse un usuario activo con rol Mozo."})
    if mesa.estado == EstadoMesa.OCUPADA or Atencion.objects.filter(
        mesa=mesa, estado__in=ACTIVE_ATTENTION_STATES
    ).exists():
        raise ConflictError("No se puede cambiar el Mozo mientras la mesa tiene una atención activa.")

    before = _snapshot_mesa(mesa)
    mesa.mozo_asignado = mozo
    mesa.save(update_fields=("mozo_asignado", "actualizada_en"))
    registrar_evento(
        actor=actor, entidad="operacion.Mesa", objeto_id=mesa.pk,
        accion="asignar_mozo", antes=before, despues=_snapshot_mesa(mesa),
    )
    return mesa


@transaction.atomic
def iniciar_atencion(*, actor, mesa_id):
    try:
        mesa = Mesa.objects.select_for_update(of=("self",)).select_related("mozo_asignado").get(pk=mesa_id)
    except Mesa.DoesNotExist as exc:
        raise ValidationError({"mesa": "La mesa no existe."}) from exc

    if mesa.estado != EstadoMesa.DISPONIBLE:
        raise ConflictError("Sólo se puede iniciar atención en una mesa DISPONIBLE.")
    if mesa.mozo_asignado is None or not mesa.mozo_asignado.is_active:
        raise ValidationError({"mozo": "La mesa debe tener asignado un Mozo activo."})
    if actor.roles_asignados.filter(activo=True, rol__codigo=CodigoRol.MOZO).exists():
        if mesa.mozo_asignado_id != actor.pk:
            raise PermissionDenied("El Mozo sólo puede iniciar atención en una mesa de su alcance.")
    if Atencion.objects.filter(mesa=mesa, estado__in=ACTIVE_ATTENTION_STATES).exists():
        raise ConflictError("La mesa ya tiene una atención activa.")

    before = _snapshot_mesa(mesa)
    try:
        with transaction.atomic():
            atencion = Atencion.objects.create(
                mesa=mesa,
                mozo=mesa.mozo_asignado,
                iniciada_por=actor,
                estado=EstadoAtencion.ABIERTA,
            )
    except IntegrityError as exc:
        raise ConflictError("La mesa ya tiene una atención activa.") from exc

    mesa.estado = EstadoMesa.OCUPADA
    mesa.save(update_fields=("estado", "actualizada_en"))
    registrar_evento(
        actor=actor,
        entidad="operacion.Atencion",
        objeto_id=atencion.pk,
        accion="iniciar",
        despues=_snapshot_atencion(atencion),
    )
    registrar_evento(
        actor=actor,
        entidad="operacion.Mesa",
        objeto_id=mesa.pk,
        accion="ocupar",
        antes=before,
        despues=_snapshot_mesa(mesa),
    )
    return atencion


@transaction.atomic
def cambiar_estado_mesa(*, actor, mesa_id, estado):
    try:
        estado = EstadoMesa(estado)
    except ValueError as exc:
        raise ValidationError({"estado": "Estado de mesa inválido."}) from exc

    mesa = Mesa.objects.select_for_update().get(pk=mesa_id)
    transitions = {
        EstadoMesa.DISPONIBLE: {EstadoMesa.RESERVADA, EstadoMesa.FUERA_SERVICIO},
        EstadoMesa.RESERVADA: {EstadoMesa.DISPONIBLE, EstadoMesa.FUERA_SERVICIO},
        EstadoMesa.LIMPIEZA: {EstadoMesa.DISPONIBLE},
        EstadoMesa.FUERA_SERVICIO: {EstadoMesa.DISPONIBLE},
    }
    if estado not in transitions.get(mesa.estado, set()):
        raise ConflictError(f"Transición de mesa no permitida: {mesa.estado} → {estado}.")
    if Atencion.objects.filter(mesa=mesa, estado__in=ACTIVE_ATTENTION_STATES).exists():
        raise ConflictError("La mesa tiene una atención activa.")

    before = _snapshot_mesa(mesa)
    mesa.estado = estado
    mesa.save(update_fields=("estado", "actualizada_en"))
    registrar_evento(
        actor=actor, entidad="operacion.Mesa", objeto_id=mesa.pk,
        accion="cambiar_estado", antes=before, despues=_snapshot_mesa(mesa),
    )
    return mesa


def _hay_relaciones_en_app(instancia, app_label):
    for relation in instancia._meta.related_objects:
        if relation.related_model._meta.app_label == app_label:
            manager = getattr(instancia, relation.get_accessor_name(), None)
            if manager is not None and manager.exists():
                return True
    return False


@transaction.atomic
def anular_atencion(*, actor, atencion_id):
    if not actor.has_perm("operacion.cancel_attention"):
        raise PermissionDenied("No tienes permiso para anular atenciones.")
    try:
        atencion = Atencion.objects.select_for_update().select_related("mesa").get(pk=atencion_id)
    except Atencion.DoesNotExist as exc:
        raise ValidationError({"atencion": "La atención no existe."}) from exc
    if atencion.estado != EstadoAtencion.ABIERTA:
        raise ConflictError("Sólo se puede anular una atención ABIERTA.")
    if _hay_relaciones_en_app(atencion, "pedidos") or _hay_relaciones_en_app(atencion, "caja"):
        raise ConflictError("No se puede anular una atención con pedidos o movimientos de Caja.")

    before_atencion = _snapshot_atencion(atencion)
    before_mesa = _snapshot_mesa(atencion.mesa)
    atencion.estado = EstadoAtencion.ANULADA
    atencion.finalizada_en = timezone.now()
    atencion.save(update_fields=("estado", "finalizada_en"))
    mesa = Mesa.objects.select_for_update().get(pk=atencion.mesa_id)
    mesa.estado = EstadoMesa.LIMPIEZA
    mesa.save(update_fields=("estado", "actualizada_en"))
    registrar_evento(
        actor=actor, entidad="operacion.Atencion", objeto_id=atencion.pk,
        accion="anular", antes=before_atencion, despues=_snapshot_atencion(atencion),
    )
    registrar_evento(
        actor=actor, entidad="operacion.Mesa", objeto_id=mesa.pk,
        accion="limpieza_por_anulacion", antes=before_mesa, despues=_snapshot_mesa(mesa),
    )
    return atencion


@transaction.atomic
def cerrar_atencion_con_saldo_cero(*, atencion_id, saldo_pendiente, actor=None):
    """Cierre interno para Caja; saldo debe provenir de su cálculo servidor, nunca del cliente."""
    try:
        saldo = Decimal(str(saldo_pendiente))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValidationError({"saldo_pendiente": "El saldo calculado por Caja no es válido."}) from exc
    if saldo != Decimal("0.00"):
        raise ConflictError("La atención sólo se cierra cuando el saldo pendiente es cero.")

    try:
        atencion = Atencion.objects.select_for_update().select_related("mesa").get(pk=atencion_id)
    except Atencion.DoesNotExist as exc:
        raise ValidationError({"atencion": "La atención no existe."}) from exc
    if atencion.estado not in {
        EstadoAtencion.ABIERTA,
        EstadoAtencion.PENDIENTE_PAGO,
        EstadoAtencion.PAGADA,
    }:
        raise ConflictError("La atención no está en un estado que pueda cerrarse.")

    before_atencion = _snapshot_atencion(atencion)
    if atencion.estado != EstadoAtencion.PAGADA:
        atencion.estado = EstadoAtencion.PAGADA
        atencion.save(update_fields=("estado",))
        registrar_evento(
            actor=actor, entidad="operacion.Atencion", objeto_id=atencion.pk,
            accion="saldo_pagado", antes=before_atencion, despues=_snapshot_atencion(atencion),
        )
    before_close = _snapshot_atencion(atencion)
    before_mesa = _snapshot_mesa(atencion.mesa)
    atencion.estado = EstadoAtencion.CERRADA
    atencion.finalizada_en = timezone.now()
    atencion.save(update_fields=("estado", "finalizada_en"))
    mesa = Mesa.objects.select_for_update().get(pk=atencion.mesa_id)
    mesa.estado = EstadoMesa.LIMPIEZA
    mesa.save(update_fields=("estado", "actualizada_en"))
    registrar_evento(
        actor=actor, entidad="operacion.Atencion", objeto_id=atencion.pk,
        accion="cerrar", antes=before_close, despues=_snapshot_atencion(atencion),
    )
    registrar_evento(
        actor=actor, entidad="operacion.Mesa", objeto_id=mesa.pk,
        accion="limpieza_por_cierre", antes=before_mesa, despues=_snapshot_mesa(mesa),
    )
    return atencion
