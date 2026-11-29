"""Tipos de reporte disponibles. Autor: Emerson Flores Calsina."""

from django.db import migrations

# S13, p. 24: tuplas fijas (código, nombre, descripción, requiere fechas).
TIPOS = (
    ("ventas-diarias", "Ventas por día", "Pedidos e ingresos de cada día del rango, sin pedidos cancelados.", True),
    ("ventas-producto", "Ventas por producto", "Unidades, ingresos y participación de cada producto y categoría.", True),
    ("inventario", "Inventario valorizado", "Stock, mínimo, valor a precio de venta y productos por reponer.", False),
    ("usuarios", "Usuarios por rol", "Cuentas activas e inactivas de cada rol.", False),
    ("entregas", "Desempeño de entregas", "Entregas, duración promedio y cumplimiento por repartidor.", True),
)


def crear(apps, schema_editor):
    TipoReporte = apps.get_model("reportes", "TipoReporte")
    for codigo, nombre, descripcion, fechas in TIPOS:
        TipoReporte.objects.update_or_create(
            codigo=codigo, defaults={"nombre": nombre, "descripcion": descripcion, "requiere_fechas": fechas}
        )


class Migration(migrations.Migration):
    dependencies = [("reportes", "0001_initial")]
    operations = [migrations.RunPython(crear, migrations.RunPython.noop)]
