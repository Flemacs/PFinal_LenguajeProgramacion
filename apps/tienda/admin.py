"""Datos de la tienda en Django Admin. Autor: Emerson Flores Calsina."""

from django.contrib import admin

from .models import HistorialEstadoPedido, InfoPedido, MensajeContacto, Notificacion, Promocion


@admin.register(Promocion)
class PromocionAdmin(admin.ModelAdmin):
    list_display = ["codigo", "nombre", "descuento", "fecha_inicio", "fecha_fin", "activa"]
    list_filter = ["activa"]
    search_fields = ["codigo", "nombre"]


@admin.register(MensajeContacto)
class MensajeContactoAdmin(admin.ModelAdmin):
    list_display = ["nombre", "correo", "fecha", "atendido"]
    list_filter = ["atendido"]


class SoloLectura(admin.ModelAdmin):
    """Los registros de pedidos se crean por los servicios; aquí solo se consultan."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(InfoPedido)
class InfoPedidoAdmin(SoloLectura):
    list_display = ["pedido", "metodo_pago", "tipo_entrega", "distrito", "descuento"]
    list_filter = ["metodo_pago", "tipo_entrega"]


@admin.register(HistorialEstadoPedido)
class HistorialEstadoPedidoAdmin(SoloLectura):
    list_display = ["pedido", "fecha", "estado_anterior", "estado_actual"]


@admin.register(Notificacion)
class NotificacionAdmin(SoloLectura):
    list_display = ["usuario", "mensaje", "fecha", "leida"]
    list_filter = ["leida"]


# ---------------------------------------------------------------- características y personalizadas
from .models import FichaProducto, Presentacion, Sabor, SolicitudPersonalizada  # noqa: E402


class PresentacionInline(admin.TabularInline):
    model = Presentacion
    extra = 1


class SaborInline(admin.TabularInline):
    model = Sabor
    extra = 1


@admin.register(FichaProducto)
class FichaProductoAdmin(admin.ModelAdmin):
    """Tamaños con precio y sabores de cada producto (también en Gestión → Inventario)."""

    list_display = ["producto", "etiqueta", "anticipacion"]
    search_fields = ["producto__nombre", "producto__codigo"]
    inlines = [PresentacionInline, SaborInline]


@admin.register(SolicitudPersonalizada)
class SolicitudPersonalizadaAdmin(admin.ModelAdmin):
    list_display = ["pk", "nombre", "ocasion", "fecha_evento", "precio_estimado", "precio_cotizado", "estado"]
    list_filter = ["estado", "ocasion"]
    search_fields = ["nombre", "telefono", "correo"]
