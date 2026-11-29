"""Rutas de inventario. Autor: Emerson Flores Calsina."""

from django.urls import path

from . import views

app_name = "inventario"

urlpatterns = [
    path("gestion/inventario/", views.inventario, name="inventario"),
    path("gestion/inventario/<int:producto_id>/editar/", views.inventario_editar, name="editar"),
    path("gestion/inventario/movimientos/", views.movimientos, name="movimientos"),
    path("gestion/inventario/movimientos/nuevo/", views.movimiento_nuevo, name="movimiento_nuevo"),
    path("gestion/proveedores/", views.proveedores, name="proveedores"),
    path("gestion/proveedores/nuevo/", views.proveedor_form, name="proveedor_nuevo"),
    path("gestion/proveedores/<int:pk>/editar/", views.proveedor_form, name="proveedor_editar"),
    path("gestion/proveedores/<int:pk>/eliminar/", views.proveedor_eliminar, name="proveedor_eliminar"),
]
