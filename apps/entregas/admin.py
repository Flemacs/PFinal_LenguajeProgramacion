"""Entregas en Django Admin (solo consulta). Autor: Emerson Flores Calsina."""

from django.contrib import admin

from .models import Entrega


@admin.register(Entrega)
class EntregaAdmin(admin.ModelAdmin):
    list_display = ["pedido", "repartidor", "estado", "fecha_asignacion", "fecha_salida", "fecha_llegada"]
    list_filter = ["estado"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
