"""Extracción de datos y registro de reportes. Autor: Emerson Flores Calsina."""

import csv
import io
import json

from django.contrib.auth import get_user_model
from django.db.models import DecimalField, ExpressionWrapper, F
from django.db.models.functions import Coalesce, TruncDate

from apps.catalogo.models import Producto
from apps.entregas.models import Entrega
from apps.inventario.servicios import STOCK_MINIMO_POR_DEFECTO
from apps.pedidos.models import DetallePedido
from apps.pedidos.reportes import neutralizar_celda
from apps.usuarios.permisos import rol_de
from . import analisis
from .models import Reporte

_IMPORTE = ExpressionWrapper(F("precio_unitario") * F("cantidad"), output_field=DecimalField(max_digits=20, decimal_places=2))


def _detalles(inicio, fin):
    return DetallePedido.objects.annotate(dia=TruncDate("pedido__fecha")).filter(dia__range=(inicio, fin))


def datos_ventas_diarias(inicio, fin):
    return list(
        _detalles(inicio, fin)
        .annotate(
            importe=_IMPORTE,
            descuento=Coalesce("pedido__info__descuento", 0, output_field=DecimalField(max_digits=10, decimal_places=2)),
        )
        .values("importe", "descuento", "pedido_id", fecha=F("dia"), estado=F("pedido__estado"))
    )


def datos_ventas_producto(inicio, fin):
    return list(
        _detalles(inicio, fin)
        .annotate(importe=_IMPORTE)
        .values(
            "cantidad",
            "importe",
            codigo=F("producto__codigo"),
            nombre=F("producto__nombre"),
            categoria=F("producto__categoria__nombre"),
            estado=F("pedido__estado"),
        )
    )


def datos_inventario(inicio=None, fin=None):
    productos = Producto.objects.select_related("categoria", "inventario")
    return [
        {
            "codigo": p.codigo,
            "producto": p.nombre,
            "categoria": p.categoria.nombre,
            "stock": p.stock,
            "minimo": p.inventario.stock_minimo if hasattr(p, "inventario") else STOCK_MINIMO_POR_DEFECTO,
            "precio": p.precio,
            "activo": p.activo,
        }
        for p in productos
    ]


def datos_usuarios(inicio=None, fin=None):
    return [{"rol": rol_de(u), "activo": u.is_active} for u in get_user_model().objects.select_related("perfil__rol")]


def datos_entregas(inicio, fin):
    entregas = Entrega.objects.select_related("repartidor").annotate(dia=TruncDate("fecha_asignacion")).filter(
        dia__range=(inicio, fin)
    )
    return [
        {"repartidor": e.nombre_repartidor, "estado": e.estado, "duracion": e.duracion_minutos, "estimado": e.tiempo_estimado}
        for e in entregas
    ]


# S14, p. 16 y p. 19: diccionario de funciones; cada tipo apunta a su extractor y su análisis.
GENERADORES = {
    "ventas-diarias": (datos_ventas_diarias, analisis.ventas_diarias),
    "ventas-producto": (datos_ventas_producto, analisis.ventas_por_producto),
    "inventario": (datos_inventario, analisis.inventario_valorizado),
    "usuarios": (datos_usuarios, analisis.usuarios_por_rol),
    "entregas": (datos_entregas, analisis.desempeno_entregas),
}


def generar(tipo, *, usuario, inicio=None, fin=None, guardar=True):
    """CU06, pasos 6-7: obtiene los datos, los analiza y deja constancia del reporte."""
    extraer, analizar = GENERADORES[tipo.codigo]
    resultado = analizar(extraer(inicio, fin))
    if guardar:
        Reporte.objects.create(
            tipo=tipo,
            usuario=usuario,
            fecha_inicio=inicio if tipo.requiere_fechas else None,
            fecha_fin=fin if tipo.requiere_fechas else None,
            parametros={"inicio": str(inicio or ""), "fin": str(fin or "")},
            filas=len(resultado.filas),
        )
    return resultado


def a_csv(resultado):
    """Exportación (punto de inclusión de CU06). BOM para que Excel lea las tildes."""
    salida = io.StringIO()
    salida.write("﻿")
    escritor = csv.writer(salida, delimiter=";")
    escritor.writerow(resultado.columnas)
    for fila in resultado.filas:
        escritor.writerow([neutralizar_celda(v) if isinstance(v, str) else v for v in fila])
    return salida.getvalue()


def a_json(resultado):
    """S14, p. 16 y p. 10: diccionarios por comprensión, uno por fila, con zip de columnas."""
    datos = {
        "resumen": {k: v for k, v in resultado.resumen.items()},
        "filas": [dict(zip(resultado.columnas, fila)) for fila in resultado.filas],
    }
    return json.dumps(datos, ensure_ascii=False, indent=2, default=str)
