"""Reportes en Django Admin. Autor: Emerson Flores Calsina."""

from django.contrib import admin

from .models import Reporte, TipoReporte


@admin.register(TipoReporte)
class TipoReporteAdmin(admin.ModelAdmin):
    """Los tipos dependen de funciones del código; aquí solo se edita la descripción."""

    list_display = ["nombre", "codigo", "requiere_fechas"]
    readonly_fields = ["codigo", "requiere_fechas"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Reporte)
class ReporteAdmin(admin.ModelAdmin):
    list_display = ["tipo", "usuario", "fecha", "fecha_inicio", "fecha_fin", "filas"]
    list_filter = ["tipo"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
