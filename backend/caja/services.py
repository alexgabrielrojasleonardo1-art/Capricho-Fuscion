from decimal import Decimal, InvalidOperation

from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from auditoria.services import registrar_evento
from operacion.models import Atencion, EstadoAtencion
from operacion.services import cerrar_atencion_con_saldo_cero
from pedidos.models import EstadoPedido, Pedido

from .models import Caja, EstadoCaja, EstadoPago, MetodoPago, Pago


class CajaConflict(APIException):
    status_code = 409
    default_detail = "La operación entra en conflicto con el estado de Caja."
    default_code = "conflict"


def _require(actor, permission):
    if not getattr(actor, "is_authenticated", False) or not actor.has_perm(permission):
        raise PermissionDenied("No tienes permiso para realizar esta operación de Caja.")


def saldo_atencion(atencion_id):
    try:
        atencion = Atencion.objects.prefetch_related("pedidos__lineas", "pagos").get(pk=atencion_id)
    except Atencion.DoesNotExist as exc:
        raise ValidationError({"atencion": "La atención no existe."}) from exc
    pedidos = atencion.pedidos.exclude(
        estado__in=(EstadoPedido.ANULADO, EstadoPedido.PENDIENTE_APROBACION)
    )
    total_consumo = sum((pedido.total for pedido in pedidos), Decimal("0.00"))
    total_pagado = atencion.pagos.filter(estado=EstadoPago.REGISTRADO).aggregate(total=Sum("monto"))["total"] or Decimal("0.00")
    saldo = total_consumo - total_pagado
    return {
        "atencion": atencion,
        "total_consumo": total_consumo.quantize(Decimal("0.01")),
        "total_pagado": total_pagado.quantize(Decimal("0.01")),
        "saldo_pendiente": saldo.quantize(Decimal("0.01")),
    }


@transaction.atomic
def abrir_caja(*, actor, monto_apertura):
    _require(actor, "caja.add_caja")
    try:
        monto = Decimal(str(monto_apertura))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValidationError({"monto_apertura": "Ingresa un monto válido."}) from exc
    if not monto.is_finite() or monto < 0 or monto.as_tuple().exponent < -2:
        raise ValidationError({"monto_apertura": "El monto debe ser positivo o cero y tener hasta dos decimales."})
    try:
        caja = Caja.objects.create(abierta_por=actor, monto_apertura=monto)
    except IntegrityError as exc:
        raise CajaConflict("Ya existe una caja abierta.") from exc
    registrar_evento(actor=actor, entidad="caja.Caja", objeto_id=caja.pk, accion="abrir",
                     despues={"monto_apertura": str(monto), "estado": caja.estado})
    return caja


@transaction.atomic
def cerrar_caja(*, actor, caja_id, monto_declarado):
    _require(actor, "caja.manage_caja")
    try:
        declarado = Decimal(str(monto_declarado))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValidationError({"monto_declarado": "Ingresa el monto contado en caja."}) from exc
    if not declarado.is_finite() or declarado < 0 or declarado.as_tuple().exponent < -2:
        raise ValidationError({"monto_declarado": "El monto debe ser positivo o cero y tener hasta dos decimales."})
    try:
        caja = Caja.objects.select_for_update().get(pk=caja_id)
    except Caja.DoesNotExist as exc:
        raise ValidationError({"caja": "La caja no existe."}) from exc
    if caja.estado != EstadoCaja.ABIERTA:
        raise CajaConflict("La caja ya está cerrada.")
    efectivo = caja.pagos.filter(estado=EstadoPago.REGISTRADO, metodo=MetodoPago.EFECTIVO).aggregate(
        total=Sum("monto")
    )["total"] or Decimal("0.00")
    esperado = (caja.monto_apertura + efectivo).quantize(Decimal("0.01"))
    caja.estado = EstadoCaja.CERRADA
    caja.cerrada_por = actor
    caja.cerrada_en = timezone.now()
    caja.monto_cierre_declarado = declarado
    caja.monto_cierre_esperado = esperado
    caja.save(update_fields=("estado", "cerrada_por", "cerrada_en", "monto_cierre_declarado", "monto_cierre_esperado"))
    registrar_evento(actor=actor, entidad="caja.Caja", objeto_id=caja.pk, accion="cerrar",
                     antes={"estado": EstadoCaja.ABIERTA},
                     despues={"estado": caja.estado, "monto_esperado": str(esperado),
                              "monto_declarado": str(declarado), "diferencia": str(declarado - esperado)})
    return caja


@transaction.atomic
def registrar_pago(*, actor, atencion_id, monto, metodo, clave_idempotencia):
    _require(actor, "caja.add_pago")
    try:
        monto = Decimal(str(monto))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValidationError({"monto": "Ingresa un monto válido."}) from exc
    if not monto.is_finite() or monto <= 0 or monto.as_tuple().exponent < -2:
        raise ValidationError({"monto": "El pago debe ser mayor que cero y tener hasta dos decimales."})
    if metodo not in MetodoPago.values:
        raise ValidationError({"metodo": "Selecciona un método de pago válido."})
    existing = Pago.objects.filter(clave_idempotencia=clave_idempotencia).first()
    if existing:
        if (existing.atencion_id, existing.monto, existing.metodo, existing.registrado_por_id) != (
            atencion_id, monto, metodo, actor.pk
        ):
            raise CajaConflict("La clave de idempotencia ya se usó con otros datos.")
        return existing, False
    try:
        atencion = Atencion.objects.select_for_update().get(pk=atencion_id)
    except Atencion.DoesNotExist as exc:
        raise ValidationError({"atencion": "La atención no existe."}) from exc
    if atencion.estado not in (EstadoAtencion.ABIERTA, EstadoAtencion.PENDIENTE_PAGO, EstadoAtencion.PAGADA):
        raise CajaConflict("La atención no acepta pagos en su estado actual.")
    existing = Pago.objects.filter(clave_idempotencia=clave_idempotencia).first()
    if existing:
        if (existing.atencion_id, existing.monto, existing.metodo, existing.registrado_por_id) != (
            atencion_id, monto, metodo, actor.pk
        ):
            raise CajaConflict("La clave de idempotencia ya se usó con otros datos.")
        return existing, False
    info = saldo_atencion(atencion.pk)
    if monto > info["saldo_pendiente"]:
        raise ValidationError({"monto": "El pago supera el saldo pendiente de la atención."})
    caja = Caja.objects.select_for_update().filter(estado=EstadoCaja.ABIERTA).first()
    if caja is None:
        raise CajaConflict("No hay una caja abierta para registrar el pago.")
    try:
        with transaction.atomic():
            pago = Pago.objects.create(
                caja=caja, atencion=atencion, monto=monto, metodo=metodo,
                registrado_por=actor, clave_idempotencia=clave_idempotencia,
            )
    except IntegrityError as exc:
        existing = Pago.objects.filter(clave_idempotencia=clave_idempotencia).first()
        if existing and existing.atencion_id == atencion_id and existing.monto == monto and existing.metodo == metodo:
            return existing, False
        raise CajaConflict("La solicitud de pago colisionó con otra operación concurrente.") from exc
    remaining = saldo_atencion(atencion.pk)["saldo_pendiente"]
    prior_state = atencion.estado
    atencion.estado = EstadoAtencion.PAGADA if remaining == 0 else EstadoAtencion.PENDIENTE_PAGO
    if atencion.estado != prior_state:
        atencion.save(update_fields=("estado",))
    registrar_evento(actor=actor, entidad="caja.Pago", objeto_id=pago.pk, accion="registrar",
                     despues={"atencion_id": atencion.pk, "monto": str(monto), "metodo": metodo,
                              "estado_atencion": atencion.estado, "saldo_pendiente": str(remaining)})
    return pago, True


@transaction.atomic
def anular_pago(*, actor, pago_id, motivo):
    _require(actor, "caja.cancel_pago")
    try:
        pago = Pago.objects.select_for_update().select_related("atencion", "caja").get(pk=pago_id)
        atencion = Atencion.objects.select_for_update().get(pk=pago.atencion_id)
    except Pago.DoesNotExist as exc:
        raise ValidationError({"pago": "El pago no existe."}) from exc
    if pago.estado != EstadoPago.REGISTRADO:
        raise CajaConflict("Sólo se anulan pagos registrados.")
    if pago.caja.estado != EstadoCaja.ABIERTA:
        raise CajaConflict("El pago pertenece a una caja ya cerrada.")
    if atencion.estado == EstadoAtencion.CERRADA:
        raise CajaConflict("No se anulan pagos de una atención ya cerrada.")
    pago.estado = EstadoPago.ANULADO
    pago.anulado_por = actor
    pago.anulado_en = timezone.now()
    pago.motivo_anulacion = motivo
    pago.save(update_fields=("estado", "anulado_por", "anulado_en", "motivo_anulacion"))
    saldo = saldo_atencion(atencion.pk)["saldo_pendiente"]
    atencion.estado = EstadoAtencion.PAGADA if saldo == 0 else EstadoAtencion.PENDIENTE_PAGO
    atencion.save(update_fields=("estado",))
    registrar_evento(actor=actor, entidad="caja.Pago", objeto_id=pago.pk, accion="anular",
                     antes={"estado": EstadoPago.REGISTRADO},
                     despues={"estado": pago.estado, "motivo": motivo, "saldo_pendiente": str(saldo)})
    return pago


@transaction.atomic
def cerrar_atencion_caja(*, actor, atencion_id):
    _require(actor, "caja.manage_caja")
    try:
        Atencion.objects.select_for_update().get(pk=atencion_id)
    except Atencion.DoesNotExist as exc:
        raise ValidationError({"atencion": "La atención no existe."}) from exc
    info = saldo_atencion(atencion_id)
    if info["saldo_pendiente"] != Decimal("0.00"):
        raise CajaConflict("La atención sólo se cierra cuando el saldo pendiente es cero.")
    return cerrar_atencion_con_saldo_cero(
        atencion_id=atencion_id, saldo_pendiente=info["saldo_pendiente"], actor=actor
    )
