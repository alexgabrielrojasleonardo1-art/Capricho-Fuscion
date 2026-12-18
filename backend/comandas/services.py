"""Generación idempotente y transiciones controladas de comandas."""

import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction
from django.core.exceptions import PermissionDenied
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from auditoria.services import registrar_evento
from catalogo.models import ModalidadPreparacion
from pedidos.models import EstadoPedido, LineaPedido, Pedido
from usuarios.models import CodigoRol

from .models import Comanda, ComandaItem, EstadoComanda

logger = logging.getLogger(__name__)


class ConflictError(APIException):
    status_code = 409
    default_detail = "La operación entra en conflicto con el estado actual."
    default_code = "conflict"


def _emitir(comanda, accion):
    payload = {
        "type": "comanda.evento",
        "data": {
            "accion": accion,
            "comanda_id": comanda.pk,
            "pedido_id": comanda.pedido_id,
            "atencion_id": comanda.pedido.atencion_id,
            "estacion": comanda.estacion.codigo.lower(),
            "estado": comanda.estado,
        },
    }
    groups = [f"comandas.estacion.{comanda.estacion.codigo.lower()}", "comandas.supervisores"]
    groups.append(f"comandas.atencion.{comanda.pedido.atencion_id}")
    groups.append(f"comandas.mozo.{comanda.pedido.atencion.mozo_id}")

    def send_after_commit():
        layer = get_channel_layer()
        if layer is None:
            return
        try:
            for group in groups:
                async_to_sync(layer.group_send)(group, payload)
        except Exception:
            # PostgreSQL es la fuente de verdad; una caída del transporte no revierte el pedido.
            logger.warning("No fue posible publicar el evento de comanda %s; se recuperará por API.", comanda.pk)

    transaction.on_commit(send_after_commit)


@transaction.atomic
def generar_comandas(pedido_id, *, actor=None):
    pedido = Pedido.objects.select_for_update().select_related("atencion").get(pk=pedido_id)
    if pedido.estado not in {EstadoPedido.CONFIRMADO, EstadoPedido.LISTO}:
        raise ConflictError("Sólo se generan comandas para pedidos confirmados.")
    lineas = list(pedido.lineas.filter(vigente=True).select_related("producto").prefetch_related("producto__estaciones"))
    grupos = {}
    for linea in lineas:
        producto = linea.producto
        if producto.modalidad_preparacion == ModalidadPreparacion.SIN_PREPARACION:
            continue
        estaciones = list(producto.estaciones.filter(activa=True))
        if len(estaciones) != 1:
            raise ValidationError({"pedido": "Cada producto preparado debe tener exactamente una estación activa."})
        grupos.setdefault(estaciones[0], []).append(linea)

    generadas = []
    for estacion in sorted(grupos, key=lambda item: item.codigo):
        comanda, creada = Comanda.objects.get_or_create(pedido=pedido, estacion=estacion)
        if creada:
            ComandaItem.objects.bulk_create([
                ComandaItem(
                    comanda=comanda, linea_pedido=linea, nombre_producto=linea.nombre_producto,
                    cantidad=linea.cantidad, observacion=linea.observacion,
                )
                for linea in grupos[estacion]
            ])
            registrar_evento(
                actor=actor, entidad="comandas.Comanda", objeto_id=comanda.pk,
                accion="generar", despues={"pedido_id": pedido.pk, "estacion": estacion.codigo,
                                             "items": len(grupos[estacion]), "estado": comanda.estado},
            )
        generadas.append(comanda)
        _emitir(comanda, "generada" if creada else "recuperada")

    if not generadas and pedido.estado != EstadoPedido.LISTO:
        anterior = pedido.estado
        pedido.estado = EstadoPedido.LISTO
        pedido.save(update_fields=("estado", "actualizado_en"))
        registrar_evento(
            actor=actor, entidad="pedidos.Pedido", objeto_id=pedido.pk, accion="listo_sin_preparacion",
            antes={"estado": anterior}, despues={"estado": pedido.estado},
        )
    elif generadas and pedido.estado == EstadoPedido.LISTO:
        anterior = pedido.estado
        pedido.estado = EstadoPedido.CONFIRMADO
        pedido.save(update_fields=("estado", "actualizado_en"))
        registrar_evento(
            actor=actor, entidad="pedidos.Pedido", objeto_id=pedido.pk, accion="volver_a_preparacion_por_modificacion",
            antes={"estado": anterior}, despues={"estado": pedido.estado},
        )
    return generadas


def _estado_pedido_derivado(pedido):
    estados = list(pedido.comandas.values_list("estado", flat=True))
    if not estados:
        return EstadoPedido.LISTO
    activos = [estado for estado in estados if estado != EstadoComanda.ANULADA]
    if not activos:
        return EstadoPedido.ANULADO
    listos = {EstadoComanda.LISTA, EstadoComanda.ENTREGADA}
    if all(estado == EstadoComanda.ENTREGADA for estado in activos):
        return EstadoPedido.ENTREGADO
    if all(estado in listos for estado in activos):
        return EstadoPedido.LISTO
    if any(estado in listos for estado in activos):
        return EstadoPedido.PARCIALMENTE_LISTO
    if any(estado == EstadoComanda.EN_PREPARACION for estado in activos):
        return EstadoPedido.EN_PREPARACION
    return EstadoPedido.CONFIRMADO


def _actualizar_pedido(pedido, actor):
    anterior = pedido.estado
    nuevo = _estado_pedido_derivado(pedido)
    if nuevo != anterior:
        pedido.estado = nuevo
        fields = ["estado", "actualizado_en"]
        if nuevo == EstadoPedido.ENTREGADO and pedido.entregado_en is None:
            pedido.entregado_en = timezone.now()
            fields.append("entregado_en")
        pedido.save(update_fields=fields)
        registrar_evento(
            actor=actor, entidad="pedidos.Pedido", objeto_id=pedido.pk, accion="actualizar_por_comandas",
            antes={"estado": anterior}, despues={"estado": nuevo},
        )


@transaction.atomic
def avanzar_comanda(*, actor, comanda_id, estado):
    try:
        comanda_ref = Comanda.objects.only("pedido_id").get(pk=comanda_id)
        pedido = Pedido.objects.select_for_update().select_related("atencion").get(pk=comanda_ref.pedido_id)
        comanda = Comanda.objects.select_for_update().select_related("estacion", "pedido").get(pk=comanda_id)
    except (Comanda.DoesNotExist, Pedido.DoesNotExist) as exc:
        raise ValidationError({"comanda": "La comanda no existe."}) from exc
    roles = set(actor.roles_asignados.filter(activo=True).values_list("rol__codigo", flat=True))
    admin_roles = {CodigoRol.PROPIETARIO, CodigoRol.GERENTE, CodigoRol.SUPERVISOR}
    if CodigoRol.MOZO in roles and not (admin_roles & roles) and pedido.atencion.mozo_id != actor.pk:
        raise PermissionDenied("La comanda está fuera del alcance de este Mozo.")
    station_roles = {CodigoRol.COCINA, CodigoRol.BARRA} & roles
    if station_roles and not admin_roles.intersection(roles):
        allowed_codes = {role.upper() for role in station_roles}
        if comanda.estacion.codigo not in allowed_codes:
            raise PermissionDenied("La comanda está fuera del alcance de la estación del usuario.")
    if not (admin_roles | {CodigoRol.COCINA, CodigoRol.BARRA}) & roles:
        raise PermissionDenied("El usuario no tiene un rol de preparación autorizado.")
    transitions = {
        EstadoComanda.PENDIENTE: EstadoComanda.EN_PREPARACION,
        EstadoComanda.EN_PREPARACION: EstadoComanda.LISTA,
    }
    if transitions.get(comanda.estado) != estado:
        raise ConflictError(f"Transición de comanda no permitida: {comanda.estado} → {estado}.")
    antes = comanda.estado
    comanda.estado = estado
    update_fields = ["estado", "actualizada_en"]
    if estado == EstadoComanda.LISTA:
        comanda.lista_en = timezone.now()
        update_fields.append("lista_en")
    comanda.save(update_fields=update_fields)
    _actualizar_pedido(pedido, actor)
    registrar_evento(
        actor=actor, entidad="comandas.Comanda", objeto_id=comanda.pk, accion="avanzar",
        antes={"estado": antes}, despues={"estado": comanda.estado},
    )
    _emitir(comanda, "actualizada")
    return comanda


@transaction.atomic
def entregar_comanda(*, actor, comanda_id):
    try:
        comanda_ref = Comanda.objects.only("pedido_id").get(pk=comanda_id)
        pedido = Pedido.objects.select_for_update().select_related("atencion").get(pk=comanda_ref.pedido_id)
        comanda = Comanda.objects.select_for_update().select_related("estacion", "pedido").get(pk=comanda_id)
    except (Comanda.DoesNotExist, Pedido.DoesNotExist) as exc:
        raise ValidationError({"comanda": "La comanda no existe."}) from exc
    roles = set(actor.roles_asignados.filter(activo=True).values_list("rol__codigo", flat=True))
    admin_roles = {CodigoRol.PROPIETARIO, CodigoRol.GERENTE, CodigoRol.SUPERVISOR}
    if CodigoRol.MOZO in roles and not (admin_roles & roles) and pedido.atencion.mozo_id != actor.pk:
        raise PermissionDenied("La comanda está fuera del alcance de este Mozo.")
    if not ({CodigoRol.PROPIETARIO, CodigoRol.GERENTE, CodigoRol.SUPERVISOR, CodigoRol.MOZO} & roles):
        raise PermissionDenied("El usuario no tiene un rol autorizado para entregar comandas.")
    if comanda.estado != EstadoComanda.LISTA:
        raise ConflictError("Sólo se entrega una comanda LISTA.")
    comanda.estado = EstadoComanda.ENTREGADA
    comanda.entregada_en = timezone.now()
    comanda.save(update_fields=("estado", "entregada_en", "actualizada_en"))
    _actualizar_pedido(pedido, actor)
    registrar_evento(
        actor=actor, entidad="comandas.Comanda", objeto_id=comanda.pk, accion="entregar",
        antes={"estado": EstadoComanda.LISTA}, despues={"estado": comanda.estado},
    )
    _emitir(comanda, "entregada")
    return comanda


@transaction.atomic
def anular_comandas_pendientes(pedido, *, actor, motivo):
    comandas = list(pedido.comandas.select_for_update().select_related("estacion"))
    if any(comanda.estado != EstadoComanda.PENDIENTE for comanda in comandas):
        raise ConflictError("No se anula un pedido cuando alguna comanda ya está en preparación.")
    for comanda in comandas:
        comanda.estado = EstadoComanda.ANULADA
        comanda.anulada_en = timezone.now()
        comanda.save(update_fields=("estado", "anulada_en", "actualizada_en"))
        registrar_evento(
            actor=actor, entidad="comandas.Comanda", objeto_id=comanda.pk, accion="anular_con_pedido",
            antes={"estado": EstadoComanda.PENDIENTE}, despues={"estado": comanda.estado, "motivo": motivo},
        )
        _emitir(comanda, "anulada")
    return comandas
