"""Registro de la tienda. Autor: Emerson Flores Calsina."""

from django.apps import AppConfig


class TiendaConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.tienda"
    label = "tienda"
    verbose_name = "Tienda en línea"

    def ready(self):
        # Conecta las señales que registran el historial de estados y las notificaciones.
        from . import signals  # noqa: F401
