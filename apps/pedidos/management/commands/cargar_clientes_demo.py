"""Cliente ficticio de demostración. Autor: Kevin Santiago Morales Zúñiga."""
from django.core.management.base import BaseCommand
from apps.pedidos.models import Cliente


class Command(BaseCommand):
    help = "Agrega un cliente ficticio sin sobrescribir registros ni descontar stock."

    def handle(self, *args, **options):
        cliente, creado = Cliente.objects.get_or_create(
            nombres="Cliente", apellidos="Demostración",
            correo="demo@pasteleria.example",
            defaults={"telefono": "000000000", "direccion": "Dato ficticio para la sustentación"},
        )
        self.stdout.write("Cliente ficticio creado." if creado else "Cliente ficticio existente conservado.")
