"""Entrega a domicilio de un pedido (tabla Entrega de la guía). Autor: Emerson Flores Calsina."""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models import F, Q

from apps.pedidos.models import Pedido


class Entrega(models.Model):
    class Estado(models.TextChoices):
        ASIGNADA = "asignada", "Repartidor asignado"
        EN_CAMINO = "en_camino", "En camino"
        ENTREGADA = "entregada", "Entregada"
        FALLIDA = "fallida", "Fallida (por reprogramar)"
        CANCELADA = "cancelada", "Cancelada"

    EN_CURSO = (Estado.ASIGNADA, Estado.EN_CAMINO)

    pedido = models.OneToOneField(Pedido, on_delete=models.CASCADE, related_name="entrega")
    repartidor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="entregas"
    )
    asignado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    placa_vehiculo = models.CharField(
        "placa del vehículo",
        max_length=8,
        blank=True,
        validators=[RegexValidator(r"\A[A-Z0-9]{2,4}-[A-Z0-9]{2,4}\Z", "Use el formato de placa, por ejemplo V1A-234 o 1234-AB.")],
    )
    tiempo_estimado = models.PositiveSmallIntegerField(
        "tiempo estimado (min)", default=45, validators=[MinValueValidator(5), MaxValueValidator(240)]
    )
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.ASIGNADA)
    fecha_asignacion = models.DateTimeField(auto_now_add=True)
    fecha_salida = models.DateTimeField(null=True, blank=True)
    fecha_llegada = models.DateTimeField(null=True, blank=True)
    incidencia = models.CharField(max_length=200, blank=True)
    intentos = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering = ["-fecha_asignacion", "-pk"]
        constraints = [
            models.CheckConstraint(
                condition=Q(fecha_llegada__isnull=True) | Q(fecha_salida__isnull=False, fecha_llegada__gte=F("fecha_salida")),
                name="entrega_llegada_despues_de_salida",
            ),
        ]

    @property
    def nombre_repartidor(self):
        return self.repartidor.get_full_name() or self.repartidor.get_username()

    @property
    def duracion_minutos(self):
        """Minutos entre la salida y la llegada, o None si la entrega no terminó."""
        if self.fecha_salida and self.fecha_llegada:
            return round((self.fecha_llegada - self.fecha_salida).total_seconds() / 60)
        return None

    @property
    def a_tiempo(self):
        duracion = self.duracion_minutos
        return None if duracion is None else duracion <= self.tiempo_estimado

    def __str__(self):
        return f"Entrega del pedido {self.pedido_id} · {self.get_estado_display()}"
