"""Rutas de usuarios. Autor: Emerson Flores Calsina."""

from django.urls import path

from . import views

app_name = "usuarios"

urlpatterns = [
    path("cuentas/ingresar/", views.IngresarView.as_view(), name="ingresar"),
    path("cuentas/registro/", views.registro, name="registro"),
    path("gestion/usuarios/", views.usuarios, name="lista"),
    path("gestion/usuarios/nuevo/", views.usuario_form, name="nuevo"),
    path("gestion/usuarios/<int:pk>/editar/", views.usuario_form, name="editar"),
    path("gestion/usuarios/<int:pk>/eliminar/", views.usuario_eliminar, name="eliminar"),
]
