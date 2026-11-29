"""Rutas de pedidos. Autor: Kevin Santiago Morales Zúñiga. Colaborador: Juan Velasquez."""

from django.urls import path
from . import views

urlpatterns = [
    path("clientes/", views.clientes, name="clientes"),
    path("clientes/nuevo/", views.cliente_form, name="cliente_nuevo"),
    path("clientes/<int:pk>/editar/", views.cliente_form, name="cliente_editar"),
    path(
        "clientes/<int:pk>/eliminar/", views.cliente_eliminar, name="cliente_eliminar"
    ),
    path("pedidos/", views.pedidos, name="pedidos"),
    path("pedidos/exportar/", views.pedidos_exportar, name="pedidos_exportar"),
    path("panel/", views.panel, name="panel"),
    path("pedidos/nuevo/", views.pedido_nuevo, name="pedido_nuevo"),
    path("pedidos/<int:pk>/", views.pedido_detalle, name="pedido_detalle"),
    path("disponibilidad/", views.consulta_logica, name="consulta_logica"),
]
