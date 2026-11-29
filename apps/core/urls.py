"""Rutas de inicio. Autor: Kevin Santiago Morales Zúñiga."""

from django.urls import path

from . import views

urlpatterns = [
    path("", views.inicio, name="inicio"),
]
