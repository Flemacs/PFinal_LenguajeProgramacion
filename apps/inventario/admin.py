"""Inventario en Django Admin. Autor: Emerson Flores Calsina."""

from django.contrib import admin

from .models import Inventario, MovimientoInventario, Proveedor


@admin.register(Proveedor)
class ProveedorAdmin(admin.ModelAdmin):
    list_display = ["nombre", "ruc", "telefono", "email"]
    search_fields = ["nombre", "ruc"]


@admin.register(Inventario)
class InventarioAdmin(admin.ModelAdmin):
    list_display = ["producto", "proveedor", "stock_minimo"]
    list_filter = ["proveedor"]


@admin.register(MovimientoInventario)
class MovimientoInventarioAdmin(admin.ModelAdmin):
    """Solo consulta: el historial no debe alterarse."""

    list_display = ["fecha", "producto", "tipo", "cantidad", "stock_resultante", "usuario"]
    list_filter = ["tipo"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
