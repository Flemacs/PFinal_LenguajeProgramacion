# Autor: Kevin Santiago Morales Zúñiga. Migración generada por Django.
# Generada por Django 5.2.19 el 10 de noviembre de 2026 a las 01:35 UTC.

import django.core.validators
import django.db.models.deletion
from decimal import Decimal
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Categoria",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("nombre", models.CharField(max_length=80, unique=True)),
                (
                    "descripcion",
                    models.TextField(blank=True, verbose_name="descripción"),
                ),
            ],
            options={
                "verbose_name": "categoría",
                "ordering": ["nombre"],
            },
        ),
        migrations.CreateModel(
            name="Producto",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "codigo",
                    models.CharField(
                        error_messages={
                            "unique": "Ya existe un producto con este código."
                        },
                        max_length=20,
                        unique=True,
                        validators=[
                            django.core.validators.RegexValidator(
                                "\\A[A-Z0-9-]+\\Z", "Use letras A–Z, números o guion."
                            )
                        ],
                        verbose_name="código",
                    ),
                ),
                ("nombre", models.CharField(max_length=120)),
                (
                    "descripcion",
                    models.TextField(blank=True, verbose_name="descripción"),
                ),
                (
                    "precio",
                    models.DecimalField(
                        decimal_places=2,
                        max_digits=10,
                        validators=[
                            django.core.validators.MinValueValidator(
                                Decimal("0.01"), "El precio debe ser mayor que cero."
                            )
                        ],
                    ),
                ),
                (
                    "stock",
                    models.IntegerField(
                        validators=[
                            django.core.validators.MinValueValidator(
                                0, "El stock no puede ser negativo."
                            )
                        ]
                    ),
                ),
                ("activo", models.BooleanField(default=True)),
                ("fecha_creacion", models.DateTimeField(auto_now_add=True)),
                ("fecha_actualizacion", models.DateTimeField(auto_now=True)),
                (
                    "categoria",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="productos",
                        to="catalogo.categoria",
                        verbose_name="categoría",
                    ),
                ),
            ],
            options={
                "ordering": ["nombre", "pk"],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("precio__gt", 0)), name="precio_positivo"
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("stock__gte", 0)), name="stock_no_negativo"
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("codigo__regex", "^[A-Z0-9-]+$")),
                        name="codigo_formato",
                    ),
                ],
            },
        ),
    ]
