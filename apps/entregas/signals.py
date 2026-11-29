"""Señales de entregas. Autor: Emerson Flores Calsina.

Si el personal cancela un pedido (desde Gestión o desde Entregas), su entrega en curso
se marca como cancelada para que el repartidor quede libre.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.pedidos.models import Pedido
from .models import Entrega


@receiver(post_save, sender=Pedido, dispatch_uid="entregas_cancelacion")
def cancelar_entrega(sender, instance, created, **kwargs):
    if kwargs.get("raw"):  # carga de datos con loaddata: los registros ya vienen completos
        return
    if created or instance.estado != Pedido.Estado.CANCELADO:
        return
    Entrega.objects.filter(pedido=instance).exclude(estado=Entrega.Estado.ENTREGADA).update(
        estado=Entrega.Estado.CANCELADA
    )
