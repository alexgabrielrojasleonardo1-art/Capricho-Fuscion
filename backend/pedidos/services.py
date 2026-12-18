"""Operaciones transaccionales de pedidos; nunca se confía en precios del cliente."""

from decimal import Decimal
import hashlib
import json

from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from auditoria.services import registrar_evento
from catalogo.models import ModalidadPreparacion, Producto
from operacion.models import Atencion, EstadoAtencion
from usuarios.models import CodigoRol

from .models import EstadoPedido, LineaPedido, OrigenPedido, Pedido


class ConflictError(APIException):
    status_code = 409
    default_detail = "La operación entra en conflicto con el estado actual."
    default_code = "conflict"


def _scope_mozo(actor, atencion):
    if actor.roles_asignados.filter(activo=True, rol__codigo=CodigoRol.MOZO).exists():
        if atencion.mozo_id != actor.pk:
            raise PermissionDenied("El Mozo sólo puede operar pedidos de sus propias atenciones.")


def _huella(atencion_id, lineas, observacion):
    payload = {
        "atencion": atencion_id,
        "observacion": observacion,
        "lineas": sorted([
            {"producto": int(x["producto"].pk), "cantidad": int(x["cantidad"]),
             "observacion": x.get("observacion", ""),
             "opciones_ids": sorted(int(oid) for oid in x.get("opciones_ids", []))}
            for x in lineas
        ], key=lambda x: (x["producto"], x["cantidad"], x["observacion"], tuple(x["opciones_ids"]))),
    }
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def _validar_lineas(lineas):
    ids = sorted({linea["producto"].pk for linea in lineas})
    productos = {
        item.pk: item for item in Producto.objects.select_for_update().select_related("categoria")
        .prefetch_related("estaciones").filter(pk__in=ids).order_by("pk")
    }
    resultado = []
    for entrada in lineas:
        producto = productos.get(entrada["producto"].pk)
        if producto is None or not producto.disponible or not producto.categoria.activa:
            raise ValidationError({"lineas": f"El producto {entrada['producto'].pk} no está disponible."})
        if producto.modalidad_preparacion is None:
            raise ValidationError({"lineas": f"El producto {producto.pk} aún no tiene preparación configurada."})
        estaciones = list(producto.estaciones.filter(activa=True))
        if producto.modalidad_preparacion == ModalidadPreparacion.SIN_PREPARACION and estaciones:
            raise ValidationError({"lineas": f"El producto {producto.pk} tiene una configuración de estaciones inválida."})
        if producto.modalidad_preparacion == ModalidadPreparacion.POR_ESTACION and not estaciones:
            raise ValidationError({"lineas": f"El producto {producto.pk} no tiene una estación activa."})
        if len(estaciones) > 1:
            raise ValidationError({
                "lineas": f"El producto {producto.pk} requiere varias estaciones; su distribución debe definirse antes de pedirlo."
            })
        resultado.append((producto, entrada))
    return resultado


def _crear_lineas(pedido, lineas):
    for producto, entrada in _validar_lineas(lineas):
        opciones_ids = sorted(set(entrada.get("opciones_ids") or []))
        modificaciones = []
        precio_adicional = Decimal("0.00")
        if opciones_ids:
            opciones = {
                op.pk: op
                for op in producto.opciones.filter(pk__in=opciones_ids, activa=True)
            }
            if len(opciones) != len(opciones_ids):
                raise ValidationError({"lineas": f"Alguna opción seleccionada no pertenece al producto {producto.nombre} o está inactiva."})
            for oid in opciones_ids:
                op = opciones[oid]
                modificaciones.append(op.nombre)
                precio_adicional += op.precio_adicional
        LineaPedido.objects.create(
            pedido=pedido,
            producto=producto,
            nombre_producto=producto.nombre,
            cantidad=entrada["cantidad"],
            precio_unitario=producto.precio,
            precio_adicional=precio_adicional,
            modificaciones=modificaciones,
            observacion=entrada.get("observacion", ""),
        )


@transaction.atomic
def crear_pedido(*, actor, atencion_id, lineas, observacion="", clave_idempotencia):
    huella = _huella(atencion_id, lineas, observacion)
    existente = Pedido.objects.filter(clave_idempotencia=clave_idempotencia).first()
    if existente:
        if existente.huella_solicitud != huella or existente.creado_por_id != actor.pk:
            raise ConflictError("La clave de idempotencia ya se usó con otra solicitud.")
        return existente, False

    try:
        atencion = Atencion.objects.select_for_update().select_related("mesa", "mozo").get(pk=atencion_id)
    except Atencion.DoesNotExist as exc:
        raise ValidationError({"atencion": "La atención no existe."}) from exc
    _scope_mozo(actor, atencion)
    if atencion.estado != EstadoAtencion.ABIERTA:
        raise ConflictError("Sólo se registran pedidos dentro de una atención ABIERTA.")

    try:
        with transaction.atomic():
            pedido = Pedido.objects.create(
                atencion=atencion, creado_por=actor, origen=OrigenPedido.PRESENCIAL,
                estado=EstadoPedido.CONFIRMADO, clave_idempotencia=clave_idempotencia,
                huella_solicitud=huella, observacion=observacion,
            )
            _crear_lineas(pedido, lineas)
            from comandas.services import generar_comandas

            generar_comandas(pedido.pk, actor=actor)
    except IntegrityError as exc:
        # La restricción única es el árbitro cuando dos reintentos llegan simultáneamente.
        existente = Pedido.objects.filter(clave_idempotencia=clave_idempotencia).first()
        if existente and existente.huella_solicitud == huella and existente.creado_por_id == actor.pk:
            return existente, False
        raise ConflictError("La solicitud concurrente colisionó con una clave ya utilizada.") from exc
    registrar_evento(
        actor=actor, entidad="pedidos.Pedido", objeto_id=pedido.pk, accion="confirmar_presencial",
        despues={"atencion_id": atencion.pk, "lineas": pedido.lineas.filter(vigente=True).count(),
                 "total": str(pedido.total), "estado": pedido.estado},
    )
    return pedido, True


@transaction.atomic
def crear_pedido_qr(*, mesa_token, lineas, observacion="", clave_idempotencia):
    """Registra la solicitud pública para una mesa, sin confirmarla ni crear comandas."""
    from operacion.models import Mesa

    mesa = Mesa.objects.select_for_update().filter(qr_token=mesa_token).first()
    if mesa is None:
        raise ValidationError({"mesa": "El código QR no corresponde a una mesa activa."})
    existente = Pedido.objects.filter(clave_idempotencia=clave_idempotencia).first()
    if existente:
        huella = _huella(existente.atencion_id, lineas, observacion)
        if (existente.origen != OrigenPedido.QR or existente.huella_solicitud != huella
                or existente.atencion.mesa_id != mesa.pk):
            raise ConflictError("La clave de idempotencia ya se usó con otra solicitud.")
        return existente, False
    atencion = Atencion.objects.select_for_update().filter(
        mesa=mesa, estado=EstadoAtencion.ABIERTA
    ).first()
    if atencion is None:
        raise ConflictError("La mesa todavía no tiene una atención abierta. Solicita ayuda al mozo.")
    huella = _huella(atencion.pk, lineas, observacion)
    if atencion.estado != EstadoAtencion.ABIERTA:
        raise ConflictError("La atención ya no acepta solicitudes QR.")
    try:
        with transaction.atomic():
            pedido = Pedido.objects.create(
                atencion=atencion,
                origen=OrigenPedido.QR,
                estado=EstadoPedido.PENDIENTE_APROBACION,
                creado_por=None,
                clave_idempotencia=clave_idempotencia,
                huella_solicitud=huella,
                observacion=observacion,
            )
            _crear_lineas(pedido, lineas)
    except IntegrityError as exc:
        existente = Pedido.objects.filter(clave_idempotencia=clave_idempotencia).first()
        if existente and existente.huella_solicitud == huella and existente.atencion.mesa_id == mesa.pk:
            return existente, False
        raise ConflictError("La solicitud QR colisionó con otra operación concurrente.") from exc
    registrar_evento(
        actor=None, entidad="pedidos.Pedido", objeto_id=pedido.pk, accion="solicitar_qr",
        despues={"atencion_id": atencion.pk, "lineas": pedido.lineas.filter(vigente=True).count(),
                 "estado": pedido.estado},
    )
    return pedido, True


@transaction.atomic
def aprobar_pedido_qr(*, actor, pedido_id):
    pedido = Pedido.objects.select_for_update().select_related("atencion", "atencion__mozo").filter(
        pk=pedido_id, origen=OrigenPedido.QR
    ).first()
    if pedido is None:
        raise ValidationError({"pedido": "No existe una solicitud QR con ese identificador."})
    _scope_mozo(actor, pedido.atencion)
    if pedido.estado != EstadoPedido.PENDIENTE_APROBACION:
        raise ConflictError("Sólo se aprueban pedidos QR pendientes.")
    if pedido.atencion.estado != EstadoAtencion.ABIERTA:
        raise ConflictError("La atención ya no está abierta.")
    for linea in pedido.lineas.filter(vigente=True).select_related("producto", "producto__categoria"):
        if (not linea.producto.disponible or not linea.producto.categoria.activa
                or linea.producto.precio != linea.precio_unitario):
            raise ConflictError(
                f"El producto {linea.nombre_producto} cambió de disponibilidad o precio. "
                "Informa al cliente y solicita un nuevo pedido."
            )
    pedido.estado = EstadoPedido.CONFIRMADO
    pedido.creado_por = actor
    pedido.save(update_fields=("estado", "creado_por", "actualizado_en"))
    from comandas.services import generar_comandas

    generar_comandas(pedido.pk, actor=actor)
    registrar_evento(
        actor=actor, entidad="pedidos.Pedido", objeto_id=pedido.pk, accion="aprobar_qr",
        antes={"estado": EstadoPedido.PENDIENTE_APROBACION},
        despues={"estado": pedido.estado, "atencion_id": pedido.atencion_id},
    )
    return pedido


def _tiene_comandas(pedido):
    # Frontera compatible con el módulo Comandas futuro; una orden ya enviada no se altera aquí.
    for relation in pedido._meta.related_objects:
        if relation.related_model._meta.app_label == "comandas":
            manager = getattr(pedido, relation.get_accessor_name(), None)
            if manager is not None and manager.exists():
                return True
    return False


@transaction.atomic
def modificar_pedido(*, actor, pedido_id, datos):
    try:
        pedido = Pedido.objects.select_for_update().select_related("atencion").get(pk=pedido_id)
    except Pedido.DoesNotExist as exc:
        raise ValidationError({"pedido": "El pedido no existe."}) from exc
    _scope_mozo(actor, pedido.atencion)
    if pedido.estado not in {EstadoPedido.CONFIRMADO, EstadoPedido.LISTO} or pedido.entregado_en:
        raise ConflictError("Sólo se modifica un pedido no entregado que aún no está en preparación.")
    if _tiene_comandas(pedido):
        raise ConflictError("El pedido ya tiene comandas; no se altera una preparación enviada.")
    antes = {"observacion": pedido.observacion, "total": str(pedido.total)}
    if "observacion" in datos:
        pedido.observacion = datos["observacion"]
    pedido.save(update_fields=("observacion", "actualizado_en"))
    if "lineas" in datos:
        pedido.lineas.filter(vigente=True).update(vigente=False)
        _crear_lineas(pedido, datos["lineas"])
        from comandas.services import generar_comandas

        generar_comandas(pedido.pk, actor=actor)
    registrar_evento(
        actor=actor, entidad="pedidos.Pedido", objeto_id=pedido.pk, accion="modificar",
        antes=antes, despues={"observacion": pedido.observacion, "total": str(pedido.total)},
    )
    return pedido


@transaction.atomic
def anular_pedido(*, actor, pedido_id, motivo):
    try:
        pedido = Pedido.objects.select_for_update().select_related("atencion").get(pk=pedido_id)
    except Pedido.DoesNotExist as exc:
        raise ValidationError({"pedido": "El pedido no existe."}) from exc
    _scope_mozo(actor, pedido.atencion)
    if pedido.estado not in {EstadoPedido.PENDIENTE_APROBACION, EstadoPedido.CONFIRMADO, EstadoPedido.LISTO} or pedido.entregado_en:
        raise ConflictError("Sólo se anula un pedido pendiente o confirmado antes de su preparación.")
    if _tiene_comandas(pedido):
        from comandas.services import anular_comandas_pendientes

        anular_comandas_pendientes(pedido, actor=actor, motivo=motivo)
    antes = {"estado": pedido.estado, "total": str(pedido.total)}
    pedido.estado = EstadoPedido.ANULADO
    pedido.anulado_por = actor
    pedido.anulado_en = timezone.now()
    pedido.motivo_anulacion = motivo
    pedido.save(update_fields=("estado", "anulado_por", "anulado_en", "motivo_anulacion", "actualizado_en"))
    registrar_evento(
        actor=actor, entidad="pedidos.Pedido", objeto_id=pedido.pk, accion="anular",
        antes=antes, despues={"estado": pedido.estado, "motivo": motivo},
    )
    return pedido


@transaction.atomic
def entregar_pedido_sin_preparacion(*, actor, pedido_id):
    try:
        pedido = Pedido.objects.select_for_update().select_related("atencion").get(pk=pedido_id)
    except Pedido.DoesNotExist as exc:
        raise ValidationError({"pedido": "El pedido no existe."}) from exc
    _scope_mozo(actor, pedido.atencion)
    if pedido.estado != EstadoPedido.LISTO or pedido.comandas.exists():
        raise ConflictError("Esta acción sólo entrega pedidos LISTOS sin comandas de preparación.")
    pedido.estado = EstadoPedido.ENTREGADO
    pedido.entregado_en = timezone.now()
    pedido.save(update_fields=("estado", "entregado_en", "actualizado_en"))
    registrar_evento(
        actor=actor, entidad="pedidos.Pedido", objeto_id=pedido.pk, accion="entregar_sin_preparacion",
        antes={"estado": EstadoPedido.LISTO}, despues={"estado": pedido.estado},
    )
    return pedido
