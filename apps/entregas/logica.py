"""Programación lógica: repartidores disponibles. Autor: Emerson Flores Calsina.

CU08, paso 3: el administrador asigna «un repartidor disponible». Un repartidor está
ocupado si tiene alguna entrega en curso; está libre si es repartidor activo y no está
ocupado. La regla usa negación (~) de pyDatalog.
"""

from pyDatalog import Logic, pyDatalog

REGLAS = """
ocupado(R) <= asignado(R, E) & en_curso(E)
libre(R) <= repartidor(R) & ~ocupado(R)
"""


def repartidores_libres(repartidores, entregas):
    """`repartidores`: ids activos; `entregas`: pares (repartidor, en_curso: bool). Devuelve ids libres."""
    anterior = Logic(True)
    try:
        Logic()
        pyDatalog.load(REGLAS)
        # Hechos base para que todos los predicados existan.
        pyDatalog.assert_fact("repartidor", -1)
        pyDatalog.assert_fact("asignado", -1, -1)
        pyDatalog.assert_fact("en_curso", -1)
        # S13, pp. 16-18: enumerate da un identificador a cada entrega.
        for numero, (repartidor, en_curso) in enumerate(entregas, start=1):
            pyDatalog.assert_fact("asignado", int(repartidor), numero)
            if en_curso:
                pyDatalog.assert_fact("en_curso", numero)
        for repartidor in repartidores:
            pyDatalog.assert_fact("repartidor", int(repartidor))
        respuesta = pyDatalog.ask("libre(R)")
        return sorted(f[0] for f in (respuesta.answers if respuesta else []) if f[0] != -1)
    finally:
        Logic(anterior)
