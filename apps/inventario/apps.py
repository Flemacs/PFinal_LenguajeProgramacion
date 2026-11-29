"""Registro de la aplicación de inventario. Autor: Emerson Flores Calsina."""

from django.apps import AppConfig


class InventarioConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.inventario"
    label = "inventario"
    verbose_name = "Inventario"

    def ready(self):
        # Registra automáticamente los movimientos causados por ventas, cancelaciones y ediciones.
        from . import signals  # noqa: F401
