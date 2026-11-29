"""Registro de clientes y pedidos. Autor: Kevin Santiago Morales Zúñiga."""

from django.apps import AppConfig


class PedidosConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.pedidos"
    # Conserva la identidad usada por las migraciones y los permisos existentes.
    label = "pedidos"
    verbose_name = "Clientes y pedidos"
