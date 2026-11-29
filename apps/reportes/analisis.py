"""Análisis de datos con Pandas y NumPy. Autor: Emerson Flores Calsina.

Cada función recibe una lista de diccionarios (una instantánea de la base) y devuelve un
Resultado; no consulta ni modifica la base de datos (CU06: «los datos utilizados no se
modifican durante la generación»). Los importes se convierten a float solo para el
análisis estadístico y se redondean a dos decimales al presentarlos.

Fuentes del curso: S16 (ndarray, máscaras, ufuncs) y S17 (Series, DataFrame, loc,
dividir-aplicar-combinar).
"""

from collections import namedtuple

import numpy as np
import pandas as pd

# S14, p. 13: tupla nombrada con las partes de un reporte.
Resultado = namedtuple("Resultado", "columnas filas resumen grafico")
VACIO = Resultado([], [], {}, [])


def _grafico(etiquetas, valores):
    """Barras horizontales: porcentaje de cada valor respecto del máximo (broadcasting, S16, p. 27)."""
    valores = np.asarray(valores, dtype=float)
    if valores.size == 0 or valores.max() <= 0:
        return []
    porcentajes = np.round(valores / valores.max() * 100, 1)
    # Las cantidades enteras (unidades, cuentas) se muestran sin decimales.
    return [
        (str(e), int(v) if float(v).is_integer() else round(float(v), 2), float(p))
        for e, v, p in zip(etiquetas, valores, porcentajes)
    ]


def ventas_diarias(registros):
    """registros: {pedido_id, fecha, estado, importe, descuento} por cada detalle de pedido."""
    if not registros:
        return VACIO
    tabla = pd.DataFrame(registros)
    # S16, p. 24: máscara booleana para excluir pedidos cancelados sin bucles.
    tabla = tabla.loc[tabla["estado"] != "cancelado"].copy()
    if tabla.empty:
        return VACIO
    tabla["importe"] = tabla["importe"].astype(float)
    tabla["descuento"] = tabla["descuento"].astype(float)
    # El descuento se guarda por pedido: se cuenta una sola vez por pedido.
    descuentos = tabla.drop_duplicates("pedido_id").groupby("fecha")["descuento"].sum()
    # S17, p. 17: dividir por fecha, aplicar agregaciones y combinar en un DataFrame.
    dias = tabla.groupby("fecha").agg(pedidos=("pedido_id", "nunique"), bruto=("importe", "sum"))
    dias["descuento"] = descuentos
    dias["ingresos"] = dias["bruto"] - dias["descuento"]
    dias = dias.reset_index().sort_values("fecha")
    ingresos = dias["ingresos"].to_numpy()
    mejor = dias.loc[dias["ingresos"].idxmax()]
    resumen = {
        "Días con ventas": int(ingresos.size),
        "Pedidos": int(dias["pedidos"].sum()),
        "Ingresos totales (S/)": round(float(np.sum(ingresos)), 2),
        "Promedio diario (S/)": round(float(np.mean(ingresos)), 2),
        "Mediana diaria (S/)": round(float(np.median(ingresos)), 2),
        "Desviación estándar (S/)": round(float(np.std(ingresos)), 2),
        "Mejor día": f"{mejor['fecha']:%d/%m/%Y} (S/ {mejor['ingresos']:.2f})",
        "Ticket promedio (S/)": round(float(np.sum(ingresos) / dias["pedidos"].sum()), 2),
    }
    filas = [
        [f"{f:%d/%m/%Y}", int(p), round(b, 2), round(d, 2), round(i, 2)]
        for f, p, b, d, i in dias[["fecha", "pedidos", "bruto", "descuento", "ingresos"]].itertuples(index=False)
    ]
    if len(dias) > 31:
        # Rangos largos: el gráfico suma por semana (lunes) para seguir siendo legible.
        semanas = dias.assign(semana=pd.to_datetime(dias["fecha"]).dt.to_period("W-SUN").dt.start_time)
        por_semana = semanas.groupby("semana")["ingresos"].sum()
        grafico = _grafico([f"Sem. {s:%d/%m}" for s in por_semana.index], por_semana.to_numpy())
    else:
        grafico = _grafico([f"{f:%d/%m}" for f in dias["fecha"]], ingresos)
    return Resultado(["Fecha", "Pedidos", "Bruto (S/)", "Descuentos (S/)", "Ingresos (S/)"], filas, resumen, grafico)


def ventas_por_producto(registros):
    """registros: {codigo, nombre, categoria, cantidad, importe, estado} por detalle."""
    if not registros:
        return VACIO
    tabla = pd.DataFrame(registros)
    tabla = tabla.loc[tabla["estado"] != "cancelado"].copy()
    if tabla.empty:
        return VACIO
    tabla["importe"] = tabla["importe"].astype(float)
    productos = (
        tabla.groupby(["codigo", "nombre", "categoria"], as_index=False)
        .agg(unidades=("cantidad", "sum"), ingresos=("importe", "sum"))
        .sort_values(["unidades", "ingresos"], ascending=False)
    )
    total = productos["ingresos"].sum()
    # Operación vectorizada: participación de cada producto en una sola expresión.
    productos["participacion"] = np.round(productos["ingresos"] / total * 100, 1)
    categorias = tabla.groupby("categoria")["importe"].sum().sort_values(ascending=False)
    resumen = {
        "Productos vendidos": int(len(productos)),
        "Unidades": int(productos["unidades"].sum()),
        "Ingresos (S/)": round(float(total), 2),
        "Producto líder": productos.iloc[0]["nombre"],
        "Categoría líder": f"{categorias.index[0]} ({categorias.iloc[0] / total * 100:.1f} %)",
    }
    filas = [
        [c, p, cat, int(u), round(i, 2), float(pa)]
        for c, p, cat, u, i, pa in productos.itertuples(index=False)
    ]
    grafico = _grafico(productos["nombre"].head(10), productos["unidades"].head(10))
    return Resultado(["Código", "Producto", "Categoría", "Unidades", "Ingresos (S/)", "Participación (%)"], filas, resumen, grafico)


def inventario_valorizado(registros):
    """registros: {codigo, producto, categoria, stock, minimo, precio, activo}."""
    if not registros:
        return VACIO
    tabla = pd.DataFrame(registros)
    tabla["precio"] = tabla["precio"].astype(float)
    stock = tabla["stock"].to_numpy(dtype=np.int64)
    minimo = tabla["minimo"].to_numpy(dtype=np.int64)
    activo = tabla["activo"].to_numpy(dtype=bool)
    tabla["valor"] = np.round(tabla["precio"].to_numpy() * stock, 2)
    # np.where elige el texto según la máscara combinada (S16, pp. 24-25).
    tabla["situacion"] = np.where(~activo, "Inactivo", np.where(stock == 0, "Agotado", np.where(stock <= minimo, "Reponer", "Suficiente")))
    por_categoria = tabla.groupby("categoria")["valor"].sum().sort_values(ascending=False)
    resumen = {
        "Productos": int(len(tabla)),
        "Unidades": int(stock.sum()),
        "Valor total (S/)": round(float(tabla["valor"].sum()), 2),
        "Por reponer": int(np.sum(activo & (stock <= minimo))),
        "Agotados": int(np.sum(activo & (stock == 0))),
    }
    tabla = tabla.sort_values(["situacion", "producto"])
    filas = [
        [r.codigo, r.producto, r.categoria, int(r.stock), int(r.minimo), round(r.precio, 2), round(r.valor, 2), r.situacion]
        for r in tabla.itertuples(index=False)
    ]
    grafico = _grafico(por_categoria.index, por_categoria.to_numpy())
    return Resultado(["Código", "Producto", "Categoría", "Stock", "Mínimo", "Precio (S/)", "Valor (S/)", "Situación"], filas, resumen, grafico)


def usuarios_por_rol(registros):
    """registros: {rol, activo}."""
    if not registros:
        return VACIO
    tabla = pd.DataFrame(registros)
    # crosstab arma la tabla de frecuencias rol × estado.
    cruce = pd.crosstab(tabla["rol"], tabla["activo"]).reindex(columns=[True, False], fill_value=0)
    cruce["total"] = cruce.sum(axis=1)
    resumen = {"Cuentas": int(len(tabla)), "Activas": int(tabla["activo"].sum()), "Roles con cuentas": int(len(cruce))}
    filas = [[rol, int(fila[True]), int(fila[False]), int(fila["total"])] for rol, fila in cruce.iterrows()]
    return Resultado(["Rol", "Activas", "Inactivas", "Total"], filas, resumen, _grafico(cruce.index, cruce["total"]))


def desempeno_entregas(registros):
    """registros: {repartidor, estado, duracion (min o None), estimado}."""
    if not registros:
        return VACIO
    tabla = pd.DataFrame(registros)
    tabla["entregada"] = tabla["estado"] == "entregada"
    tabla["fallida"] = tabla["estado"] == "fallida"
    tabla["duracion"] = pd.to_numeric(tabla["duracion"], errors="coerce")
    tabla["a_tiempo"] = tabla["entregada"] & (tabla["duracion"] <= tabla["estimado"])
    grupos = tabla.groupby("repartidor").agg(
        entregas=("estado", "count"),
        entregadas=("entregada", "sum"),
        fallidas=("fallida", "sum"),
        duracion=("duracion", "mean"),
        a_tiempo=("a_tiempo", "sum"),
    )
    grupos["cumplimiento"] = np.where(grupos["entregadas"] > 0, np.round(grupos["a_tiempo"] / grupos["entregadas"] * 100, 1), 0.0)
    duraciones = tabla["duracion"].dropna().to_numpy()
    resumen = {
        "Entregas": int(len(tabla)),
        "Entregadas": int(tabla["entregada"].sum()),
        "Fallidas": int(tabla["fallida"].sum()),
        "Duración promedio (min)": round(float(np.mean(duraciones)), 1) if duraciones.size else "—",
        "Entregas a tiempo (%)": round(float(tabla["a_tiempo"].sum() / max(tabla["entregada"].sum(), 1) * 100), 1),
    }
    filas = [
        [rep, int(g.entregas), int(g.entregadas), int(g.fallidas), "—" if pd.isna(g.duracion) else round(float(g.duracion), 1), float(g.cumplimiento)]
        for rep, g in grupos.iterrows()
    ]
    return Resultado(
        ["Repartidor", "Entregas", "Entregadas", "Fallidas", "Duración promedio (min)", "A tiempo (%)"],
        filas,
        resumen,
        _grafico(grupos.index, grupos["entregadas"]),
    )
