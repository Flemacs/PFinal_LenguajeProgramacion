"""Señales que mantienen el historial de inventario. Autor: Emerson Flores Calsina.

CU05, postcondición «el inventario se actualiza automáticamente tras un pedido»: sin
modificar los servicios originales, se escucha la creación de detalles de pedido, la
cancelación de pedidos y la edición de productos para dejar constancia de cada cambio.
"""

from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from apps.catalogo.models import Producto
from apps.pedidos.models import DetallePedido, Pedido
from .models import MovimientoInventario
from .servicios import registrar_automatico

Tipo = MovimientoInventario.Tipo


@receiver(pre_save, sender=Producto, dispatch_uid="inventario_stock_anterior")
def recordar_stock(sender, instance, **kwargs):
    if kwargs.get("raw"):  # carga de datos con loaddata: los registros ya vienen completos
        return
    instance._stock_anterior = (
        None
        if instance.pk is None
        else Producto.objects.filter(pk=instance.pk).values_list("stock", flat=True).first()
    )


@receiver(post_save, sender=Producto, dispatch_uid="inventario_edicion_producto")
def movimiento_por_edicion(sender, instance, created, **kwargs):
    """Alta de producto (stock inicial) o cambio de stock desde Gestión de productos."""
    if kwargs.get("raw"):  # carga de datos con loaddata: los registros ya vienen completos
        return
    anterior = getattr(instance, "_stock_anterior", None)
    if created or anterior is None:
        registrar_automatico(instance, Tipo.INICIAL, instance.stock, instance.stock, "Alta del producto")
    elif anterior != instance.stock:
        registrar_automatico(
            instance, Tipo.AJUSTE, instance.stock - anterior, instance.stock, "Edición en Gestión de productos"
        )


@receiver(post_save, sender=DetallePedido, dispatch_uid="inventario_venta")
def movimiento_por_venta(sender, instance, created, **kwargs):
    """Ambos servicios crean el detalle y enseguida descuentan el stock de la fila bloqueada."""
    if kwargs.get("raw"):  # carga de datos con loaddata: los registros ya vienen completos
        return
    if not created:
        return
    stock_actual = Producto.objects.filter(pk=instance.producto_id).values_list("stock", flat=True).first() or 0
    registrar_automatico(
        instance.producto,
        Tipo.VENTA,
        -instance.cantidad,
        stock_actual - instance.cantidad,
        f"Pedido {instance.pedido_id}",
        usuario=instance.pedido.creado_por,
        pedido=instance.pedido,
    )


@receiver(post_save, sender=Pedido, dispatch_uid="inventario_cancelacion")
def movimiento_por_cancelacion(sender, instance, created, **kwargs):
    """Al cancelar, los servicios reponen el stock antes de guardar el nuevo estado."""
    if kwargs.get("raw"):  # carga de datos con loaddata: los registros ya vienen completos
        return
    anterior = getattr(instance, "_estado_anterior", "")  # lo guarda apps.tienda.signals
    if created or instance.estado != Pedido.Estado.CANCELADO or anterior in ("", Pedido.Estado.CANCELADO):
        return
    stocks = dict(
        Producto.objects.filter(detallepedido__pedido=instance).values_list("pk", "stock")
    )
    for detalle in instance.detalles.select_related("producto"):
        registrar_automatico(
            detalle.producto,
            Tipo.DEVOLUCION,
            detalle.cantidad,
            stocks.get(detalle.producto_id, 0),
            f"Cancelación del pedido {instance.pk}",
            pedido=instance,
        )
