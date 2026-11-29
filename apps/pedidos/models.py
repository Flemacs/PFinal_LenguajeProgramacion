"""Datos de pedidos. Autor: Kevin Santiago Morales Zúñiga."""

import uuid
from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from apps.catalogo.funciones import valor_stock
from apps.catalogo.models import Producto


class Cliente(models.Model):
    """S15, pp. 14 y 25: entidad que hereda del modelo de Django."""

    nombres = models.CharField(max_length=80)
    apellidos = models.CharField(max_length=80)
    telefono = models.CharField(
        "teléfono",
        max_length=20,
        validators=[
            RegexValidator(
                r"\A\+?[0-9 ()-]{6,20}\Z",
                "Ingrese un teléfono válido de 6 a 20 caracteres.",
            )
        ],
    )
    correo = models.EmailField(blank=True)
    direccion = models.TextField("dirección", blank=True)

    class Meta:
        ordering = ["apellidos", "nombres", "pk"]

    def __str__(self):
        return f"{self.nombres} {self.apellidos}"


class Pedido(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        CONFIRMADO = "confirmado", "Confirmado"
        EN_PREPARACION = "en_preparacion", "En preparación"
        ENTREGADO = "entregado", "Entregado"
        CANCELADO = "cancelado", "Cancelado"

    cliente = models.ForeignKey(
        Cliente, on_delete=models.PROTECT, related_name="pedidos"
    )
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    fecha = models.DateTimeField(auto_now_add=True)
    estado = models.CharField(
        max_length=20, choices=Estado.choices, default=Estado.PENDIENTE
    )
    observaciones = models.TextField(blank=True)
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)

    class Meta:
        ordering = ["-fecha", "-pk"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    estado__in=[
                        "pendiente",
                        "confirmado",
                        "en_preparacion",
                        "entregado",
                        "cancelado",
                    ]
                ),
                name="pedido_estado_valido",
            )
        ]

    @property
    def total(self):
        # S14, pp. 19-20: reutiliza una función pura, sin duplicar totales en la tabla.
        return valor_stock((d.precio_unitario, d.cantidad) for d in self.detalles.all())

    def __str__(self):
        return f"Pedido {self.pk} · {self.get_estado_display()}"


class DetallePedido(models.Model):
    pedido = models.ForeignKey(
        Pedido, on_delete=models.CASCADE, related_name="detalles"
    )
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT)
    cantidad = models.IntegerField(validators=[MinValueValidator(1)])
    precio_unitario = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["pedido", "producto"], name="detalle_producto_unico"
            ),
            models.CheckConstraint(
                condition=models.Q(cantidad__gt=0), name="detalle_cantidad_positiva"
            ),
            models.CheckConstraint(
                condition=models.Q(precio_unitario__gt=0),
                name="detalle_precio_positivo",
            ),
        ]

    @property
    def subtotal(self):
        return self.precio_unitario * self.cantidad

    def __str__(self):
        return f"{self.producto.codigo} × {self.cantidad}"
