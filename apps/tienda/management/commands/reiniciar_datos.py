"""Instala los datos de demostración ya cargados. Autor: Emerson Flores Calsina.

Uso (desde la carpeta del proyecto, con el entorno virtual activo):
    python manage.py reiniciar_datos

1. Aplica las migraciones pendientes (crea las tablas si la base está vacía).
2. Borra TODOS los datos de la base configurada en .env (pide confirmación).
3. Carga apps/tienda/fixtures/datos_mistiniano.json: personal, 40 clientes, 26 productos,
   proveedores, promociones y unos 4 meses de pedidos, entregas, inventario y avisos.

Todas las cuentas usan la contraseña Pasteles-Demo-2026 (cámbiela con changepassword).
Use --si para no pedir confirmación.
"""

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection

FIXTURE = "datos_mistiniano"


class Command(BaseCommand):
    help = "Borra la base y carga los datos de demostración de la Pastelería Mistiniano."

    def add_arguments(self, parser):
        parser.add_argument("--si", action="store_true", help="No pedir confirmación.")

    def handle(self, *args, **opciones):
        base = connection.settings_dict["NAME"]
        if not opciones["si"]:
            respuesta = input(f"Se borrarán todos los datos de la base «{base}». ¿Continuar? (s/n): ")
            if respuesta.strip().lower() not in ("s", "si", "sí"):
                raise CommandError("Operación cancelada; la base no se modificó.")
        self.stdout.write("1/3 Aplicando migraciones…")
        call_command("migrate", verbosity=0)
        self.stdout.write("2/3 Vaciando la base…")
        call_command("flush", interactive=False, verbosity=0)
        self.stdout.write("3/3 Cargando los datos de demostración…")
        call_command("loaddata", FIXTURE, verbosity=0)
        self.stdout.write(self.style.SUCCESS("Datos cargados. Ingrese con admin / Pasteles-Demo-2026."))
