"""Programación lógica: productos que necesitan reposición. Autor: Emerson Flores Calsina.

CU05, extensión «Alerta de bajo stock»: un producto necesita reposición si está activo y
su stock es menor o igual al mínimo configurado. La deducción la hace pyDatalog.
"""

from pyDatalog import Logic, pyDatalog

REGLAS = """
reponer(P) <= activo(P) & stock(P, S) & minimo(P, M) & (S <= M)
agotado(P) <= activo(P) & stock(P, 0)
"""


def productos_a_reponer(registros):
    """Recibe diccionarios {id, activo, stock, minimo}; devuelve (ids a reponer, ids agotados)."""
    anterior = Logic(True)
    try:
        Logic()
        pyDatalog.load(REGLAS)
        pyDatalog.assert_fact("activo", -1)
        pyDatalog.assert_fact("stock", -1, 1)
        pyDatalog.assert_fact("minimo", -1, 0)
        for r in registros:
            pyDatalog.assert_fact("stock", int(r["id"]), int(r["stock"]))
            pyDatalog.assert_fact("minimo", int(r["id"]), int(r["minimo"]))
            if r["activo"]:
                pyDatalog.assert_fact("activo", int(r["id"]))
        reponer = pyDatalog.ask("reponer(P)")
        agotado = pyDatalog.ask("agotado(P)")
        # S14, p. 10 y S13, p. 21: conjuntos por comprensión a partir de las respuestas.
        return (
            {fila[0] for fila in (reponer.answers if reponer else [])},
            {fila[0] for fila in (agotado.answers if agotado else [])},
        )
    finally:
        Logic(anterior)
