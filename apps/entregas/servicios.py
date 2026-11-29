"""Transacciones de entregas (CU08). Autor: Emerson Flores Calsina."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from apps.pedidos.models import Pedido
from apps.tienda.models import InfoPedido
from apps.tienda.notificaciones import enlace_pedido_cliente, notificar
from apps.tienda.servicios import avanzar_pedido
from apps.usuarios.permisos import ADMINISTRADOR, REPARTIDOR, rol_de
from apps.usuarios.servicios import repartidores_activos, usuario_de_cliente, usuarios_con_rol
from .logica import repartidores_libres
from .models import Entrega

LISTOS_PARA_ENTREGA = (Pedido.Estado.CONFIRMADO, Pedido.Estado.EN_PREPARACION)


def pedidos_por_asignar():
    """CU08, paso 2: pedidos con delivery, confirmados y sin entrega en curso."""
    return (
        Pedido.objects.filter(
            info__tipo_entrega=InfoPedido.TipoEntrega.DELIVERY, estado__in=LISTOS_PARA_ENTREGA
        )
        .filter(Q(entrega__isnull=True) | Q(entrega__estado=Entrega.Estado.FALLIDA))
        .select_related("cliente", "info__distrito", "entrega")
        .order_by("fecha", "pk")
    )


def repartidores_disponibles():
    """Repartidores activos que Datalog deduce libres (sin entregas asignadas ni en camino)."""
    activos = list(repartidores_activos())
    entregas = Entrega.objects.filter(repartidor__in=activos).values_list("repartidor_id", "estado")
    libres = set(repartidores_libres([r.pk for r in activos], [(r, e in Entrega.EN_CURSO) for r, e in entregas]))
    return [r for r in activos if r.pk in libres]


def _exigir(usuario, rol):
    if not usuario.is_authenticated or not usuario.is_active or rol_de(usuario) != rol:
        raise PermissionDenied


def _avisar_cliente(entrega, mensaje):
    pedido = entrega.pedido
    notificar(usuario_de_cliente(pedido.cliente), mensaje, pedido=pedido, enlace=enlace_pedido_cliente(pedido))


@transaction.atomic
def asignar_entrega(*, usuario, pedido_id, repartidor, placa="", tiempo_estimado=45):
    """CU08, pasos 3-4: asigna un repartidor libre y deja el pedido «en preparación» (en proceso)."""
    _exigir(usuario, ADMINISTRADOR)
    # of=("self",): PostgreSQL no bloquea el lado opcional de un LEFT JOIN (info).
    pedido = Pedido.objects.select_for_update(of=("self",)).select_related("info").get(pk=pedido_id)
    info = getattr(pedido, "info", None)
    if info is None or info.tipo_entrega != InfoPedido.TipoEntrega.DELIVERY:
        raise ValidationError("El pedido no es de delivery.")
    if pedido.estado not in LISTOS_PARA_ENTREGA:
        raise ValidationError("Solo se asignan pedidos confirmados o en preparación.")
    if repartidor.pk not in {r.pk for r in repartidores_disponibles()}:
        # Flujo alternativo del paso 3: no hay repartidor disponible.
        raise ValidationError("Ese repartidor no está disponible. Elija otro o deje el pedido en espera.")
    entrega = Entrega.objects.select_for_update().filter(pedido=pedido).first()
    if entrega is not None and entrega.estado != Entrega.Estado.FALLIDA:
        raise ValidationError("El pedido ya tiene una entrega en curso.")
    if entrega is None:
        entrega = Entrega(pedido=pedido)
    else:
        entrega.intentos += 1  # reprogramación de una entrega fallida
        entrega.fecha_salida = entrega.fecha_llegada = None
    entrega.repartidor = repartidor
    entrega.asignado_por = usuario
    entrega.placa_vehiculo = (placa or "").strip().upper()
    entrega.tiempo_estimado = tiempo_estimado
    entrega.estado = Entrega.Estado.ASIGNADA
    entrega.full_clean(exclude=["pedido"])
    entrega.save()
    if pedido.estado == Pedido.Estado.CONFIRMADO:
        avanzar_pedido(pedido.pk, Pedido.Estado.EN_PREPARACION)
    notificar(
        repartidor,
        f"Se te asignó la entrega del pedido {pedido.pk} ({info.distrito or 'sin distrito'}).",
        pedido=pedido,
        enlace=reverse("entregas:mis_entregas"),
    )
    _avisar_cliente(entrega, f"Asignamos a {entrega.nombre_repartidor} para entregar tu pedido {pedido.pk}.")
    return entrega


def _entrega_del_repartidor(usuario, entrega_id):
    _exigir(usuario, REPARTIDOR)
    entrega = Entrega.objects.select_for_update().select_related("pedido").get(pk=entrega_id)
    if entrega.repartidor_id != usuario.pk:
        raise PermissionDenied
    return entrega


@transaction.atomic
def iniciar_ruta(*, usuario, entrega_id):
    """El repartidor sale con el pedido: CU08, paso 5, el cliente recibe «en camino»."""
    entrega = _entrega_del_repartidor(usuario, entrega_id)
    if entrega.estado != Entrega.Estado.ASIGNADA:
        raise ValidationError("La entrega no está lista para salir.")
    entrega.estado = Entrega.Estado.EN_CAMINO
    entrega.fecha_salida = timezone.now()
    entrega.save(update_fields=["estado", "fecha_salida"])
    _avisar_cliente(
        entrega,
        f"Tu pedido {entrega.pedido_id} está en camino. Llegará en unos {entrega.tiempo_estimado} minutos.",
    )
    return entrega


@transaction.atomic
def confirmar_entrega(*, usuario, entrega_id):
    """CU08, pasos 6-7: el repartidor confirma; el pedido pasa a «Entregado»."""
    entrega = _entrega_del_repartidor(usuario, entrega_id)
    if entrega.estado != Entrega.Estado.EN_CAMINO:
        raise ValidationError("Primero marque la salida del pedido.")
    entrega.estado = Entrega.Estado.ENTREGADA
    entrega.fecha_llegada = timezone.now()
    entrega.save(update_fields=["estado", "fecha_llegada"])
    avanzar_pedido(entrega.pedido_id, Pedido.Estado.ENTREGADO)  # la señal notifica al cliente
    return entrega


@transaction.atomic
def reportar_incidencia(*, usuario, entrega_id, motivo):
    """CU08, flujo alternativo del paso 6: entrega fallida, el administrador la reprograma."""
    motivo = " ".join((motivo or "").split())
    if not motivo:
        raise ValidationError("Describa brevemente qué ocurrió.")
    entrega = _entrega_del_repartidor(usuario, entrega_id)
    if entrega.estado not in Entrega.EN_CURSO:
        raise ValidationError("La entrega ya terminó.")
    entrega.estado = Entrega.Estado.FALLIDA
    entrega.incidencia = motivo[:200]
    entrega.save(update_fields=["estado", "incidencia"])
    for admin in usuarios_con_rol(ADMINISTRADOR):
        notificar(
            admin,
            f"Entrega del pedido {entrega.pedido_id} fallida: {entrega.incidencia}",
            pedido=entrega.pedido,
            enlace=reverse("entregas:panel"),
        )
    _avisar_cliente(entrega, f"Tuvimos un problema con la entrega del pedido {entrega.pedido_id}; la reprogramaremos.")
    return entrega
