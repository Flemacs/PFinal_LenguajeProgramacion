"""Registro del catálogo. Autor: Kevin Santiago Morales Zúñiga."""

from django.apps import AppConfig


class CatalogoConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.catalogo"
    # Conserva la identidad de la aplicación y sus tablas al organizar los paquetes.
    label = "catalogo"
    verbose_name = "Catálogo"
