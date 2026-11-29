"""Datos iniciales: los cuatro roles y distritos de Arequipa.

Autor: Emerson Flores Calsina.
"""

from django.db import migrations

# S13, p. 24 y S14, p. 13: tuplas de pares fijos (nombre, puesto).
ROLES = (
    ("Cliente", "Compra en la tienda en línea"),
    ("Empleado", "Gestiona productos e inventario"),
    ("Administrador", "Gestiona usuarios, entregas, promociones y reportes"),
    ("Repartidor", "Realiza las entregas a domicilio"),
)
DISTRITOS = (
    "Arequipa (Cercado)", "Alto Selva Alegre", "Cayma", "Cerro Colorado",
    "Jacobo Hunter", "José Luis Bustamante y Rivero", "Mariano Melgar", "Miraflores",
    "Paucarpata", "Sachaca", "Socabaya", "Tiabaya", "Yanahuara",
)


def crear(apps, schema_editor):
    Rol = apps.get_model("usuarios", "Rol")
    Distrito = apps.get_model("usuarios", "Distrito")
    for nombre, puesto in ROLES:
        Rol.objects.get_or_create(nombre=nombre, defaults={"puesto": puesto})
    for nombre in DISTRITOS:
        Distrito.objects.get_or_create(nombre=nombre)


class Migration(migrations.Migration):
    dependencies = [("usuarios", "0001_initial")]
    operations = [migrations.RunPython(crear, migrations.RunPython.noop)]
