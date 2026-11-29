"""Transacciones de pedidos. Autor: Kevin Santiago Morales Zúñiga."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from apps.catalogo.models import Producto
from .logica import inferir_disponibilidad
from .models import Cliente, DetallePedido, Pedido


# S14, p. 16 y S13, p. 24: diccionario de tuplas compartido por servicios y vistas.
TRANSICIONES_ESTADO = {
    Pedido.Estado.PENDIENTE: (Pedido.Estado.CONFIRMADO, Pedido.Estado.CANCELADO),
    Pedido.Estado.CONFIRMADO: (Pedido.Estado.EN_PREPARACION, Pedido.Estado.CANCELADO),
    Pedido.Estado.EN_PREPARACION: (Pedido.Estado.ENTREGADO, Pedido.Estado.CANCELADO),
    Pedido.Estado.ENTREGADO: (),
    Pedido.Estado.CANCELADO: (),
}


def estados_siguientes(estado):
    """Devuelve las transiciones válidas; mantiene una única regla para cada estado."""
    return TRANSICIONES_ESTADO.get(estado, ())


def _autorizar(usuario):
    if not (usuario.is_authenticated and usuario.is_active and usuario.is_staff):
        raise PermissionDenied


def _repetido(token, usuario, cliente_id, lineas, observaciones):
    anterior = Pedido.objects.filter(token=token).first()
    if anterior:
        contenido = sorted(anterior.detalles.values_list("producto_id", "cantidad"))
        if (
            anterior.creado_por_id != usuario.pk
            or anterior.cliente_id != cliente_id
            or contenido != sorted(lineas)
            or anterior.observaciones != observaciones
        ):
            raise ValidationError("Esta solicitud ya fue utilizada con otros datos.")
    return anterior


@transaction.atomic
def registrar_pedido(*, usuario, cliente_id, lineas, token, observaciones=""):
    """Reserva stock al registrar; el mismo token evita un doble envío."""
    _autorizar(usuario)
    if not lineas or len(lineas) > 20:
        raise ValidationError("Registre entre 1 y 20 productos.")
    ids = [p for p, _ in lineas]  # S13, pp. 21 y 24: lista de identificadores y pares.
    if len(set(ids)) != len(ids):
        raise ValidationError(
            "No repita productos; sume sus cantidades en una sola fila."
        )
    if any(type(c) is not int or not 1 <= c <= 2147483647 for _, c in lineas):
        raise ValidationError("Las cantidades deben ser enteros positivos.")
    Cliente.objects.select_for_update().get(pk=cliente_id)
    anterior = _repetido(token, usuario, cliente_id, lineas, observaciones)
    if anterior:
        return anterior
    # Ordenar bloqueos evita tomar los mismos productos en orden inverso entre solicitudes.
    productos = list(
        Producto.objects.select_for_update().filter(pk__in=ids).order_by("pk")
    )
    if len(productos) != len(ids):
        raise ValidationError("Algún producto ya no existe.")
    por_id = {
        p.pk: p for p in productos
    }  # S14, p. 16: diccionario para acceso por clave.
    for producto_id, cantidad in lineas:
        producto = por_id[producto_id]
        hechos = [
            {"id": producto.pk, "stock": producto.stock, "activo": producto.activo}
        ]
        if producto.pk not in inferir_disponibilidad(hechos, cantidad)["cubren"]:
            raise ValidationError(
                f"{producto.nombre}: producto inactivo o stock insuficiente."
            )
    pedido = Pedido.objects.create(
        cliente_id=cliente_id,
        creado_por=usuario,
        observaciones=observaciones,
        token=token,
    )
    for producto_id, cantidad in lineas:
        producto = por_id[producto_id]
        DetallePedido.objects.create(
            pedido=pedido,
            producto=producto,
            cantidad=cantidad,
            precio_unitario=producto.precio,
        )
        Producto.objects.filter(pk=producto_id).update(
            stock=F("stock") - cantidad, fecha_actualizacion=timezone.now()
        )
    return pedido


@transaction.atomic
def cambiar_estado(*, usuario, pedido_id, nuevo_estado):
    """Cancela y repone una sola vez; los pedidos entregados conservan su historial."""
    _autorizar(usuario)
    pedido = Pedido.objects.select_for_update().get(pk=pedido_id)
    if pedido.estado == nuevo_estado:
        return pedido
    if nuevo_estado not in estados_siguientes(pedido.estado):
        raise ValidationError("El cambio de estado no está permitido.")
    if nuevo_estado == Pedido.Estado.CANCELADO:
        detalles = list(pedido.detalles.all())
        ids = [d.producto_id for d in detalles]
        # Mismo orden de bloqueo que al registrar un pedido.
        list(Producto.objects.select_for_update().filter(pk__in=ids).order_by("pk"))
        for detalle in detalles:
            Producto.objects.filter(pk=detalle.producto_id).update(
                stock=F("stock") + detalle.cantidad, fecha_actualizacion=timezone.now()
            )
    pedido.estado = nuevo_estado
    pedido.save(update_fields=["estado"])
    return pedido
