"""Autor: Kevin Santiago Morales Zúñiga."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    # Cada módulo mantiene sus rutas; aquí solo se conectan con el proyecto.
    path("", include("apps.core.urls")),
    path("", include("apps.catalogo.urls")),
    path("gestion/", include("apps.pedidos.urls")),
    path("admin/", admin.site.urls),
]
admin.site.site_header = "Mistianos · Administración"

# --- Ampliación (réplica de la guía): rutas agregadas sin modificar las anteriores. ---
# Autor: Emerson Flores Calsina.
from apps.tienda.views import inicio as landing  # noqa: E402

# La página principal pasa a ser la landing de la tienda (va primero para tener prioridad).
urlpatterns.insert(0, path("", landing, name="inicio"))
urlpatterns += [
    path("", include("apps.usuarios.urls")),
    path("", include("apps.tienda.urls")),
    path("", include("apps.inventario.urls")),
    path("", include("apps.entregas.urls")),
    path("", include("apps.reportes.urls")),
]
