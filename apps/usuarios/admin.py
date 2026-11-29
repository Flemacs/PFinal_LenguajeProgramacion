"""Administración de roles, distritos y perfiles. Autor: Emerson Flores Calsina."""

from django.contrib import admin

from .models import Distrito, PerfilUsuario, Rol


@admin.register(Distrito)
class DistritoAdmin(admin.ModelAdmin):
    search_fields = ["nombre"]


@admin.register(Rol)
class RolAdmin(admin.ModelAdmin):
    """Los cuatro roles se crean en la migración; aquí solo se edita la descripción del puesto."""

    list_display = ["nombre", "puesto"]
    readonly_fields = ["nombre"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PerfilUsuario)
class PerfilUsuarioAdmin(admin.ModelAdmin):
    """Solo consulta: las cuentas se mantienen en la página Usuarios (CU07)."""

    list_display = ["usuario", "rol", "dni", "telefono", "distrito"]
    list_filter = ["rol"]
    search_fields = ["usuario__username", "dni"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
