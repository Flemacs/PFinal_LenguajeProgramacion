"""Reportes del panel del personal. Autor: Kevin Santiago Morales Zúñiga. Colaborador: Juan Velasquez.

Solo lectura: agrega pedidos y productos sin modificar stock ni estados.
Los pedidos cancelados no cuentan como ingreso ni como unidades vendidas.
"""

from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, DecimalField, ExpressionWrapper, F, Sum
from django.utils import timezone

from apps.catalogo.models import Producto
from .models import DetallePedido, Pedido

PERIODOS = (7, 30, 90)  # Días disponibles en el filtro del panel.
CERO = Decimal("0.00")
_IMPORTE = ExpressionWrapper(
    F("precio_unitario") * F("cantidad"),
    output_field=DecimalField(max_digits=20, decimal_places=2),
)


def neutralizar_celda(texto):
    """Evita que Excel interprete como fórmula un texto que empieza por = + - @."""
    texto = str(texto)
    return "'" + texto if texto[:1] in ("=", "+", "-", "@", "\t", "\r") else texto


def resumen_panel(*, dias=None, umbral=3):
    """Devuelve conteos por estado, ingresos, ranking de productos y stock bajo."""
    pedidos = Pedido.objects.all()
    if dias:
        pedidos = pedidos.filter(fecha__gte=timezone.now() - timedelta(days=dias))
    conteos = dict(pedidos.values_list("estado").annotate(n=Count("pk")))
    por_estado = [(texto, conteos.get(valor, 0)) for valor, texto in Pedido.Estado.choices]

    detalles = DetallePedido.objects.filter(pedido__in=pedidos).exclude(
        pedido__estado=Pedido.Estado.CANCELADO
    )
    ingresos = detalles.aggregate(t=Sum(_IMPORTE))["t"] or CERO
    entregados = (
        detalles.filter(pedido__estado=Pedido.Estado.ENTREGADO).aggregate(t=Sum(_IMPORTE))["t"]
        or CERO
    )
    validos = sum(n for estado, n in conteos.items() if estado != Pedido.Estado.CANCELADO)
    promedio = (ingresos / validos).quantize(CERO) if validos else CERO
    top = (
        detalles.values("producto__codigo", "producto__nombre")
        .annotate(unidades=Sum("cantidad"), ingresos=Sum(_IMPORTE))
        .order_by("-unidades", "producto__codigo")[:5]
    )
    bajo = (
        Producto.objects.filter(activo=True, stock__lte=umbral)
        .select_related("categoria")
        .order_by("stock", "nombre")
    )
    return {
        "total_pedidos": sum(conteos.values()),
        "por_estado": por_estado,
        "ingresos": ingresos,
        "entregados": entregados,
        "promedio": promedio,
        "top_productos": list(top),
        "stock_bajo": list(bajo),
    }
