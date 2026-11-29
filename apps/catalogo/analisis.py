"""Consulta del catálogo con NumPy y Pandas.

Autor: Kevin Santiago Morales Zúñiga.
Fuentes: S16, pp. 18 y 24; S17, pp. 14-17; Guía Pandas, pp. 2-3.
La entrada es una instantánea de productos; no modifica registros ni calcula ventas.
"""

import numpy as np
import pandas as pd


def tabla_catalogo(registros):
    """Crea una tabla independiente con código, categoría, stock y estado."""
    # S14, p. 10: lista; S17, p. 15: DataFrame con columnas explícitas.
    columnas = ["codigo", "categoria", "stock", "activo"]
    tabla = pd.DataFrame(list(registros), columns=columnas)
    tabla["stock"] = pd.Series(tabla["stock"], dtype="int64")
    tabla["activo"] = pd.Series(tabla["activo"], dtype="bool")
    # S16, pp. 24-25 y Guía Pandas, p. 2: máscara y columna vectorizada.
    return tabla.assign(sin_stock=tabla["stock"].eq(0))


def resumir_catalogo(registros):
    """Resume todos los registros recibidos sin consultar la base de datos."""
    tabla = tabla_catalogo(registros)
    # S16, p. 18: ndarray homogéneo de enteros; p. 24: máscara booleana.
    cantidades = tabla["stock"].to_numpy(dtype=np.int64, copy=True)
    sin_stock = cantidades[cantidades == 0]
    # S17, p. 16: selección por etiquetas con loc.
    activos = tabla.loc[tabla["activo"], ["codigo", "stock"]]
    # S17, p. 17 y Guía Pandas, p. 2: dividir, agregar y combinar por categoría.
    grupos = (
        tabla.groupby("categoria", sort=True)
        .agg(
            productos=("codigo", "count"),
            unidades=("stock", "sum"),
            sin_stock=("sin_stock", "sum"),
        )
        .reset_index()
    )
    # S14, p. 16: diccionario; cada clave identifica un resultado de la consulta.
    return {
        "unidades": int(np.sum(cantidades)),
        "sin_stock": int(sin_stock.size),
        "activos": len(activos),
        "por_categoria": grupos.to_dict(orient="records"),
    }
