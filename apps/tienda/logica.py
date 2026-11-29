"""Programación lógica: productos alternativos con pyDatalog. Autor: Emerson Flores Calsina.

CU01, flujo alternativo del paso 2: si un producto del carrito no está disponible, el
sistema sugiere productos alternativos. La sugerencia la deduce el motor Datalog a partir
de hechos (activo, stock, categoría) y reglas Horn; Python solo carga los hechos.
Se sigue el mismo esquema de base temporal por consulta que apps/pedidos/logica.py.
"""

from pyDatalog import Logic, pyDatalog

REGLAS = """
disponible(P) <= activo(P) & stock(P, S) & (S > 0)
alternativa(P, A) <= categoria(P, C) & categoria(A, C) & disponible(A) & (P != A)
"""


def sugerir_alternativas(registros, producto_id, limite=3):
    """Devuelve ids de productos disponibles de la misma categoría que `producto_id`.

    `registros` es una lista de diccionarios {id, activo, stock, categoria}; no se modifica.
    """
    anterior = Logic(True)
    try:
        Logic()  # base de hechos independiente por consulta y por hilo
        pyDatalog.load(REGLAS)
        # Hechos base: definen los predicados aunque la lista esté vacía.
        pyDatalog.assert_fact("activo", -1)
        pyDatalog.assert_fact("stock", -1, 0)
        pyDatalog.assert_fact("categoria", -1, -1)
        for r in registros:
            pyDatalog.assert_fact("stock", int(r["id"]), int(r["stock"]))
            pyDatalog.assert_fact("categoria", int(r["id"]), int(r["categoria"]))
            if r["activo"]:
                pyDatalog.assert_fact("activo", int(r["id"]))
        respuesta = pyDatalog.ask(f"alternativa({int(producto_id)}, A)")
        ids = sorted(fila[0] for fila in (respuesta.answers if respuesta else []))
        return ids[:limite]
    finally:
        Logic(anterior)
