"""Tipos de reporte y reportes generados (tablas TipoReporte y Reporte de la guía).

Autor: Emerson Flores Calsina.
"""

from django.conf import settings
from django.db import models
from django.db.models import F, Q


class TipoReporte(models.Model):
    codigo = models.SlugField("código", max_length=40, unique=True)
    nombre = models.CharField(max_length=100)
    descripcion = models.TextField("descripción", blank=True)
    requiere_fechas = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "tipo de reporte"
        verbose_name_plural = "tipos de reporte"

    def __str__(self):
        return self.nombre


class Reporte(models.Model):
    """Registro de cada reporte generado: quién, cuándo y con qué parámetros."""

    tipo = models.ForeignKey(TipoReporte, on_delete=models.PROTECT, related_name="reportes")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    fecha = models.DateTimeField("fecha del reporte", auto_now_add=True)
    fecha_inicio = models.DateField(null=True, blank=True)
    fecha_fin = models.DateField(null=True, blank=True)
    parametros = models.JSONField(default=dict, blank=True)
    filas = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-fecha", "-pk"]
        constraints = [
            models.CheckConstraint(
                condition=Q(fecha_inicio__isnull=True) | Q(fecha_fin__isnull=True) | Q(fecha_fin__gte=F("fecha_inicio")),
                name="reporte_rango_valido",
            )
        ]

    def __str__(self):
        return f"{self.tipo} · {self.fecha:%d/%m/%Y %H:%M}"
