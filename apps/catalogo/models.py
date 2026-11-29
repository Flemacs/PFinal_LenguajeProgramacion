"""Categorías y productos. Autor: Kevin Santiago Morales Zúñiga."""

from decimal import Decimal

from django.core.validators import MinValueValidator, RegexValidator
from django.db import models


# S15, pp. 14 y 25: clases y herencia del modelo base de Django.
class Categoria(models.Model):
    """Agrupa productos y no puede eliminarse mientras esté siendo utilizada."""

    nombre = models.CharField(max_length=80, unique=True)
    descripcion = models.TextField("descripción", blank=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "categoría"

    def __str__(self):
        return self.nombre


class Producto(models.Model):
    """Define el producto y las reglas de integridad de precio, stock y código."""

    codigo = models.CharField(
        "código",
        max_length=20,
        unique=True,
        validators=[
            RegexValidator(r"\A[A-Z0-9-]+\Z", "Use letras A–Z, números o guion.")
        ],
        error_messages={"unique": "Ya existe un producto con este código."},
    )
    nombre = models.CharField(max_length=120)
    descripcion = models.TextField("descripción", blank=True)
    precio = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[
            MinValueValidator(Decimal("0.01"), "El precio debe ser mayor que cero.")
        ],
    )
    stock = models.IntegerField(
        validators=[MinValueValidator(0, "El stock no puede ser negativo.")]
    )
    activo = models.BooleanField(default=True)
    categoria = models.ForeignKey(
        Categoria,
        verbose_name="categoría",
        on_delete=models.PROTECT,
        related_name="productos",
    )
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_actualizacion = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["nombre", "pk"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(precio__gt=0), name="precio_positivo"
            ),
            models.CheckConstraint(
                condition=models.Q(stock__gte=0), name="stock_no_negativo"
            ),
            models.CheckConstraint(
                condition=models.Q(codigo__regex=r"^[A-Z0-9-]+$"), name="codigo_formato"
            ),
        ]

    def clean_fields(self, exclude=None):
        # S12, pp. 15 y 18: upper y strip normalizan una cadena de texto.
        self.codigo = self.codigo.strip().upper()
        super().clean_fields(exclude=exclude)

    def save(self, *args, **kwargs):
        # S15, p. 23: sobrescritura; S14, p. 20: argumentos variables.
        # También valida las escrituras individuales realizadas fuera de formularios.
        self.codigo = self.codigo.strip().upper()
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.codigo} · {self.nombre}"
