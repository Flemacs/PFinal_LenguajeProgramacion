"""Rutas de entregas. Autor: Emerson Flores Calsina."""

from django.urls import path

from . import views

app_name = "entregas"

urlpatterns = [
    path("gestion/entregas/", views.panel, name="panel"),
    path("gestion/entregas/pedido/<int:pedido_id>/asignar/", views.asignar, name="asignar"),
    path("gestion/entregas/pedido/<int:pedido_id>/cancelar/", views.cancelar_pedido, name="cancelar_pedido"),
    path("repartidor/entregas/", views.mis_entregas, name="mis_entregas"),
    path(
        "repartidor/entregas/<int:pk>/<str:que>/",
        views.accion,
        name="accion",
    ),
]
