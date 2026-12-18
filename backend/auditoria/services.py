from .models import EventoAuditoria


def registrar_evento(*, actor, entidad, objeto_id, accion, antes=None, despues=None):
    return EventoAuditoria.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        entidad=entidad,
        objeto_id=str(objeto_id),
        accion=accion,
        antes=antes or {},
        despues=despues or {},
    )
