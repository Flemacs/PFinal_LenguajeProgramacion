"""Transacciones de inventario y alertas. Autor: Emerson Flores Calsina."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from apps.catalogo.models import Producto
from apps.tienda.notificaciones import notificar_una_vez
from apps.usuarios.permisos import ROLES_PERSONAL, rol_de
from apps.usuarios.servicios import usuarios_con_rol
from .logica import productos_a_reponer
from .models import Inventario, MovimientoInventario

STOCK_MINIMO_POR_DEFECTO = 3


def minimo_de(producto_id):
    """Stock mínimo configurado o el valor por defecto si el producto aún no tiene inventario."""
    valor = Inventario.objects.filter(producto_id=producto_id).values_list("stock_minimo", flat=True).first()
    return STOCK_MINIMO_POR_DEFECTO if valor is None else valor


def revisar_stock_bajo(producto, stock=None):
    """CU05, paso 7: si Datalog deduce reponer(P), avisa una vez a cada administrador."""
    stock = producto.stock if stock is None else stock
    hechos = [{"id": producto.pk, "activo": producto.activo, "stock": stock, "minimo": minimo_de(producto.pk)}]
    reponer, agotado = productos_a_reponer(hechos)
    if producto.pk not in reponer:
        return False
    estado = "se agotó" if producto.pk in agotado else f"tiene {stock} unidades (stock bajo)"
    mensaje = f"Reponer {producto.codigo} · {producto.nombre}: {estado}."
    enlace = reverse("inventario:inventario") + "?bajo=1"
    for admin in usuarios_con_rol("Administrador"):
        notificar_una_vez(admin, mensaje, enlace=enlace)
    return True


def registrar_automatico(producto, tipo, cantidad, stock_resultante, motivo, *, usuario=None, pedido=None):
    """Registra un movimiento generado por otro proceso (venta, cancelación o edición)."""
    if cantidad == 0:
        return None
    movimiento = MovimientoInventario.objects.create(
        producto=producto,
        tipo=tipo,
        cantidad=cantidad,
        stock_resultante=max(stock_resultante, 0),
        motivo=motivo[:200],
        usuario=usuario,
        pedido=pedido,
    )
    revisar_stock_bajo(producto, stock_resultante)
    return movimiento


@transaction.atomic
def registrar_movimiento(*, usuario, producto_id, tipo, cantidad, motivo=""):
    """CU05, pasos 9-12: entrada, salida o ajuste manual del stock con bloqueo de fila.

    - entrada: suma `cantidad`; salida: la resta; ajuste: `cantidad` es el conteo físico.
    """
    if not usuario.is_active or rol_de(usuario) not in ROLES_PERSONAL:
        raise PermissionDenied
    if type(cantidad) is not int or cantidad < 0 or (tipo != "ajuste" and cantidad == 0):
        raise ValidationError("La cantidad debe ser un entero positivo.")
    try:
        producto = Producto.objects.select_for_update().get(pk=producto_id)
    except Producto.DoesNotExist:
        # Flujo alternativo del paso 3: producto inexistente.
        raise ValidationError("El producto no existe. Seleccione otro o regístrelo primero.") from None
    # S12, pp. 23-24: match calcula la variación según el tipo de movimiento.
    match tipo:
        case MovimientoInventario.Tipo.ENTRADA:
            variacion = cantidad
        case MovimientoInventario.Tipo.SALIDA:
            variacion = -cantidad
        case MovimientoInventario.Tipo.AJUSTE:
            variacion = cantidad - producto.stock
        case _:
            raise ValidationError("Tipo de movimiento no válido.")
    nuevo = producto.stock + variacion
    if nuevo < 0:
        raise ValidationError(f"No hay suficiente stock: quedan {producto.stock} unidades.")
    if variacion == 0:
        raise ValidationError("El conteo coincide con el stock actual; no hay nada que ajustar.")
    # update() no dispara las señales de Producto, así el movimiento no se registra dos veces.
    Producto.objects.filter(pk=producto.pk).update(stock=nuevo, fecha_actualizacion=timezone.now())
    producto.stock = nuevo
    movimiento = MovimientoInventario.objects.create(
        producto=producto,
        tipo=tipo,
        cantidad=variacion,
        stock_resultante=nuevo,
        motivo=(motivo or "").strip()[:200],
        usuario=usuario,
    )
    revisar_stock_bajo(producto, nuevo)
    return movimiento
