"""Rutas de consulta y gestión. Autor: Kevin Santiago Morales Zúñiga."""

from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import views
from .forms import AccesoPersonalForm

urlpatterns = [
    # Consulta pública y autenticación del personal con las vistas de Django.
    path("catalogo/", views.catalogo, name="catalogo"),
    path(
        "cuentas/login/",
        LoginView.as_view(
            template_name="registration/login.html",
            authentication_form=AccesoPersonalForm,
        ),
        name="login",
    ),
    path("cuentas/logout/", LogoutView.as_view(), name="logout"),
    # La protección de estas operaciones se comprueba en las vistas.
    path("gestion/productos/", views.gestion, name="gestion"),
    path("gestion/productos/nuevo/", views.producto_form, name="nuevo"),
    path("gestion/productos/<int:pk>/", views.detalle, name="detalle"),
    path("gestion/productos/<int:pk>/editar/", views.producto_form, name="editar"),
    path("gestion/productos/<int:pk>/eliminar/", views.eliminar, name="eliminar"),
]
