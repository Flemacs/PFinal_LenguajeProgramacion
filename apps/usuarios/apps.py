"""Registro de la aplicación de usuarios. Autor: Emerson Flores Calsina."""

from django.apps import AppConfig


class UsuariosConfig(AppConfig):
    """Roles (Cliente, Empleado, Administrador, Repartidor), distritos y perfiles."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.usuarios"
    label = "usuarios"
    verbose_name = "Usuarios y roles"
