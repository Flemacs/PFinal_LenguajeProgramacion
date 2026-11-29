"""Señales: historial de estados y notificaciones. Autor: Emerson Flores Calsina.

Las señales de Django permiten reaccionar a los cambios del Pedido original sin modificar
su código: cada vez que se guarda un pedido con otro estado (desde Gestión, la tienda o
las entregas) se registra una fila en HistorialEstadoPedido y se notifica al cliente.
"""

from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from apps.pedidos.models import Pedido
from apps.usuarios.servicios import usuario_de_cliente
from .models import HistorialEstadoPedido
from .notificaciones import enlace_pedido_cliente, mensaje_estado, notificar


@receiver(pre_save, sender=Pedido, dispatch_uid="tienda_estado_anterior")
def recordar_estado_anterior(sender, instance, **kwargs):
    """Guarda en el objeto el estado que tenía en la base antes de este guardado."""
    if kwargs.get("raw"):  # carga de datos con loaddata: los registros ya vienen completos
        return
    if instance.pk is None:
        instance._estado_anterior = ""
    else:
        instance._estado_anterior = (
            Pedido.objects.filter(pk=instance.pk).values_list("estado", flat=True).first() or ""
        )


@receiver(post_save, sender=Pedido, dispatch_uid="tienda_historial_estado")
def registrar_cambio_estado(sender, instance, created, **kwargs):
    if kwargs.get("raw"):  # carga de datos con loaddata: los registros ya vienen completos
        return
    anterior = getattr(instance, "_estado_anterior", "")
    if not created and anterior == instance.estado:
        return
    HistorialEstadoPedido.objects.create(
        pedido=instance, estado_anterior=anterior, estado_actual=instance.estado
    )
    # Solo los clientes con cuenta en la tienda reciben avisos.
    notificar(
        usuario_de_cliente(instance.cliente),
        mensaje_estado(instance),
        pedido=instance,
        enlace=enlace_pedido_cliente(instance),
    )
