"""Datos ficticios. Autor: Kevin Santiago Morales Zúñiga."""

from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction
from apps.catalogo.models import Categoria, Producto


class Command(BaseCommand):
    help = "Agrega datos ficticios; conserva cualquier registro existente con el mismo código."

    @transaction.atomic
    def handle(self, *args, **options):
        # S13, p. 21 y S14, p. 10: lista de categorías creada por comprensión.
        categorias = [
            Categoria.objects.get_or_create(nombre=n)[0]
            for n in ["Tortas", "Postres", "Bocaditos"]
        ]
        # S13, p. 24: tuplas dentro de una lista; estructura fija de cada producto.
        # Orden: nombre, precio, stock, índice de categoría y estado activo.
        datos = [
            ("Torta de chocolate", "68.50", 5, 0, True),
            ("Torta de vainilla", "62.00", 4, 0, True),
            ("Torta de frutos rojos", "79.90", 0, 0, True),
            ("Cheesecake individual", "12.50", 12, 1, True),
            ("Brownie artesanal", "8.00", 18, 1, True),
            ("Tres leches", "11.50", 8, 1, True),
            ("Alfajores de la casa", "4.50", 30, 2, True),
            ("Mini tartaleta", "6.00", 10, 2, False),
        ]
        creados = 0
        # S13, pp. 14 y 16: bucle for, enumerate y desempaquetado de tuplas.
        for i, (nombre, precio, stock, cat, activo) in enumerate(datos, 1):
            codigo = f"DEMO-{i:02}"
            _, creado = Producto.objects.get_or_create(
                codigo=codigo,
                # S14, p. 16: diccionario de valores iniciales por nombre de campo.
                defaults={
                    "nombre": nombre,
                    "precio": Decimal(precio),
                    "stock": stock,
                    "categoria": categorias[cat],
                    "activo": activo,
                    "descripcion": "Producto ficticio de demostración académica.",
                },
            )
            creados += creado
            if not creado:
                self.stdout.write(f"{codigo}: existente, conservado sin cambios.")
        self.stdout.write(self.style.SUCCESS(f"{creados} productos creados."))
