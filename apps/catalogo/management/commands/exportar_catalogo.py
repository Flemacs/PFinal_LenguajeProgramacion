"""Exportación de lectura con Pandas. Autor: Kevin Santiago Morales Zúñiga.

Fuente: Guía Laboratorio Python Pandas, p. 3, exportación con to_csv.
"""

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db.models import F

from apps.catalogo.analisis import tabla_catalogo
from apps.catalogo.models import Producto


class Command(BaseCommand):
    """S15, pp. 14 y 25: clase propia que hereda el comando base de Django."""

    help = "Exporta una instantánea del catálogo a CSV sin modificar productos."

    def add_arguments(self, parser):
        parser.add_argument(
            "salida", type=Path, help="Archivo CSV nuevo que se creará."
        )

    def handle(self, *args, **options):
        salida = options["salida"]
        if salida.exists():
            raise CommandError(
                "El archivo ya existe. Elija otra ruta para no sobrescribirlo."
            )
        registros = Producto.objects.values(
            "codigo", "stock", "activo", categoria_nombre=F("categoria__nombre")
        )
        # S14, p. 16: diccionarios con nombres uniformes para el análisis.
        datos = [
            dict(
                codigo=r["codigo"],
                categoria=r["categoria_nombre"],
                stock=r["stock"],
                activo=r["activo"],
            )
            for r in registros
        ]
        tabla = tabla_catalogo(datos)
        # Guía Pandas, p. 3: archivo UTF-8, sin índice artificial.
        try:
            with salida.open("x", encoding="utf-8-sig", newline="") as archivo:
                tabla.to_csv(archivo, index=False)
        except OSError as error:
            raise CommandError(f"No se pudo crear el CSV: {error}") from error
        self.stdout.write(
            self.style.SUCCESS(f"Catálogo exportado: {len(tabla)} productos.")
        )
