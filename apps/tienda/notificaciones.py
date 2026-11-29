"""Envío de notificaciones dentro del sistema. Autor: Emerson Flores Calsina.

Punto de inclusión de CU02 y CU08 («Notificar al cliente») y de CU05 («Alerta de bajo
stock»). Las notificaciones se guardan en la base y se muestran en el encabezado.
"""

from django.urls import reverse

from apps.pedidos.models import Pedido
from .models import Notificacion

# S14, p. 16: diccionario que traduce cada estado del pedido en un mensaje para el cliente.
MENSAJES_ESTADO = {
    Pedido.Estado.PENDIENTE: "Recibimos tu pedido {n}. Te avisaremos cuando lo confirmemos.",
    Pedido.Estado.CONFIRMADO: "Tu pedido {n} fue confirmado.",
    Pedido.Estado.EN_PREPARACION: "Tu pedido {n} está en preparación.",
    Pedido.Estado.ENTREGADO: "Tu pedido {n} fue entregado. ¡Gracias por elegirnos!",
    Pedido.Estado.CANCELADO: "Tu pedido {n} fue cancelado.",
}


def notificar(usuario, mensaje, *, pedido=None, enlace=""):
    """Crea una notificación; no hace nada si no hay usuario (cliente sin cuenta)."""
    if usuario is None:
        return None
    return Notificacion.objects.create(
        usuario=usuario, pedido=pedido, mensaje=mensaje[:200], enlace=enlace[:200]
    )


def notificar_una_vez(usuario, mensaje, *, enlace=""):
    """Evita repetir la misma alerta mientras la anterior siga sin leer."""
    if Notificacion.objects.filter(usuario=usuario, mensaje=mensaje[:200], leida=False).exists():
        return None
    return notificar(usuario, mensaje, enlace=enlace)


def enlace_pedido_cliente(pedido):
    return reverse("tienda:pedido", args=[pedido.pk])


def mensaje_estado(pedido):
    return MENSAJES_ESTADO.get(pedido.estado, "Tu pedido {n} cambió de estado.").format(n=pedido.pk)
