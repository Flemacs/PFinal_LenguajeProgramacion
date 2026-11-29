"""Proveedores, inventario e historial de movimientos. Autor: Emerson Flores Calsina.

Tablas Proveedor, Inventario e HistorialInventario del modelo lógico de la guía. La
cantidad en existencia sigue guardándose solo en Producto.stock (una única fuente de
verdad); Inventario agrega el proveedor y el nivel mínimo para las alertas.
"""

from django.conf import settings
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.db.models import Q

from apps.catalogo.models import Producto
from apps.pedidos.models import Pedido


class Proveedor(models.Model):
    nombre = models.CharField(max_length=100, unique=True)
    ruc = models.CharField(
        "RUC",
        max_length=11,
        blank=True,
        validators=[RegexValidator(r"\A(10|15|17|20)[0-9]{9}\Z", "El RUC tiene 11 dígitos y empieza con 10, 15, 17 o 20.")],
    )
    telefono = models.CharField("teléfono", max_length=20, blank=True)
    email = models.EmailField("correo", blank=True)
    direccion = models.TextField("dirección", blank=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name_plural = "proveedores"

    def __str__(self):
        return self.nombre


class Inventario(models.Model):
    """Datos de abastecimiento de un producto: proveedor y stock mínimo."""

    producto = models.OneToOneField(Producto, on_delete=models.CASCADE, related_name="inventario")
    proveedor = models.ForeignKey(
        Proveedor, null=True, blank=True, on_delete=models.SET_NULL, related_name="inventarios"
    )
    stock_minimo = models.PositiveIntegerField(
        "stock mínimo", default=3, help_text="Al llegar a este nivel se avisa al administrador."
    )

    class Meta:
        verbose_name = "inventario"
        verbose_name_plural = "inventario"

    def __str__(self):
        return f"Inventario de {self.producto}"


class MovimientoInventario(models.Model):
    """Cada cambio de stock (tabla HistorialInventario de la guía)."""

    class Tipo(models.TextChoices):
        ENTRADA = "entrada", "Entrada (compra o producción)"
        SALIDA = "salida", "Salida (merma o consumo interno)"
        AJUSTE = "ajuste", "Ajuste por conteo"
        VENTA = "venta", "Venta"
        DEVOLUCION = "devolucion", "Reposición por cancelación"
        INICIAL = "inicial", "Stock inicial"

    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name="movimientos")
    fecha = models.DateTimeField(auto_now_add=True)
    tipo = models.CharField(max_length=20, choices=Tipo.choices)
    cantidad = models.IntegerField("cantidad cambiada", help_text="Positiva si entra, negativa si sale.")
    stock_resultante = models.IntegerField(validators=[MinValueValidator(0)])
    motivo = models.CharField(max_length=200, blank=True)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    pedido = models.ForeignKey(Pedido, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["-fecha", "-pk"]
        verbose_name = "movimiento de inventario"
        verbose_name_plural = "historial de inventario"
        constraints = [
            models.CheckConstraint(condition=~Q(cantidad=0), name="movimiento_cantidad_no_cero"),
        ]

    def __str__(self):
        signo = "+" if self.cantidad > 0 else ""
        return f"{self.producto.codigo} {signo}{self.cantidad} ({self.get_tipo_display()})"
