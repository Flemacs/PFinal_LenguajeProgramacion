"""Inferencia Datalog real. Autor: Kevin Santiago Morales Zúñiga.

La base temporal contiene hechos y reglas Horn, ejecutados por pyDatalog.
Los if de ingestión no sustituyen las reglas ni hacen las deducciones.
Fuente curricular: Consigna del Proyecto Final, página 1, programación lógica.
"""

from pyDatalog import Logic, pyDatalog

REGLAS = """
disponible(P) <= activo(P) & stock(P, S) & (S > 0)
cubre(P, Q) <= requerido(Q) & disponible(P) & stock(P, S) & (S >= Q)
"""


def inferir_disponibilidad(registros, cantidad=1):
    """Recibe hechos de productos y consulta los que cubren una cantidad."""
    if type(cantidad) is not int or not 1 <= cantidad <= 2147483647:
        raise ValueError("La cantidad debe ser un entero positivo válido.")
    anterior = Logic(True)
    try:
        Logic()  # Una base independiente por consulta y por hilo de ejecución.
        pyDatalog.load(REGLAS)
        # Hechos base para definir los predicados incluso con catálogo vacío.
        pyDatalog.assert_fact("stock", -1, 0)
        pyDatalog.assert_fact("activo", -1)
        pyDatalog.assert_fact("requerido", cantidad)
        for registro in registros:
            pyDatalog.assert_fact("stock", int(registro["id"]), int(registro["stock"]))
            if registro["activo"]:
                pyDatalog.assert_fact("activo", int(registro["id"]))
        disponibles = pyDatalog.ask("disponible(P)")
        cubren = pyDatalog.ask("cubre(P, Q)")
        return {
            "disponibles": sorted(
                fila[0] for fila in (disponibles.answers if disponibles else [])
            ),
            "cubren": sorted(fila[0] for fila in (cubren.answers if cubren else [])),
        }
    finally:
        Logic(anterior)  # No deja hechos de una solicitud en la siguiente.
