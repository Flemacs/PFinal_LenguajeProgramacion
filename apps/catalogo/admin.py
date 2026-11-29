"""Autor: Kevin Santiago Morales Zúñiga."""

from django.contrib import admin
from .models import Categoria, Producto


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    """Configura la búsqueda y presentación de categorías en Django Admin."""

    list_display = ["nombre", "descripcion"]
    search_fields = ["nombre"]


@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    """Consulta productos; la edición utiliza el flujo transaccional de Gestión."""

    list_display = ["codigo", "nombre", "categoria", "precio", "stock", "activo"]
    list_filter = ["categoria", "activo"]
    search_fields = ["codigo", "nombre"]
    readonly_fields = ["fecha_creacion", "fecha_actualizacion"]
    change_form_template = "catalogo/admin_producto.html"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        # Evita editar stock desde un segundo formulario sin los bloqueos de Gestión.
        return False

    def has_delete_permission(self, request, obj=None):
        return False
