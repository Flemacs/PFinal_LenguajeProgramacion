"""Administración e historial. Autor: Kevin Santiago Morales Zúñiga."""

from django.contrib import admin
from .forms import ClienteForm
from .models import Cliente, Pedido, DetallePedido


@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    form = ClienteForm
    list_display = ["nombres", "apellidos", "telefono"]
    search_fields = ["nombres", "apellidos", "telefono"]


class DetalleInline(admin.TabularInline):
    model = DetallePedido
    fields = ["producto", "cantidad", "precio_unitario"]
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    list_display = ["id", "cliente", "fecha", "estado", "creado_por"]
    readonly_fields = [
        "cliente",
        "fecha",
        "estado",
        "creado_por",
        "observaciones",
        "token",
    ]
    inlines = [DetalleInline]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
