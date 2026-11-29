"""Rutas de reportes. Autor: Emerson Flores Calsina."""

from django.urls import path

from . import views

app_name = "reportes"

urlpatterns = [
    path("gestion/reportes/", views.inicio, name="inicio"),
    path("gestion/reportes/<slug:codigo>/", views.generar_reporte, name="generar"),
]
