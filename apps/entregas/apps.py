"""Registro de la aplicación de entregas. Autor: Emerson Flores Calsina."""

from django.apps import AppConfig


class EntregasConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.entregas"
    label = "entregas"
    verbose_name = "Entregas a domicilio"

    def ready(self):
        from . import signals  # noqa: F401
