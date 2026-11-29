"""Datos de prueba ficticios con apariencia real. Autor: Emerson Flores Calsina.

Simula varios meses de trabajo de la pastelería para que el panel, el inventario, las
entregas y los reportes muestren información verosímil durante las pruebas y la
sustentación. Todas las personas, documentos, teléfonos y correos son inventados.

Uso:
    python manage.py cargar_datos_prueba --clave "UnaClaveLarga2026"
    python manage.py cargar_datos_prueba --clave "..." --clientes 40 --pedidos 260 --dias 120 --semilla 2026

Los pedidos se crean con los mismos servicios que usa la aplicación (stock, historial,
movimientos, entregas y avisos quedan coherentes) y luego se les asignan fechas pasadas.
La misma --semilla produce siempre los mismos datos.
"""

import os
import random
import uuid
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.catalogo.models import Categoria, Producto
from apps.entregas.models import Entrega
from apps.entregas.servicios import asignar_entrega, confirmar_entrega, iniciar_ruta, reportar_incidencia
from apps.inventario.models import Inventario, MovimientoInventario, Proveedor
from apps.inventario.servicios import registrar_movimiento, revisar_stock_bajo
from apps.pedidos.models import Cliente, Pedido
from apps.pedidos.servicios import cambiar_estado, registrar_pedido
from apps.tienda.models import (
    FichaProducto,
    HistorialEstadoPedido,
    MensajeContacto,
    Notificacion,
    Presentacion,
    Promocion,
    Sabor,
    SolicitudPersonalizada,
)
from apps.tienda.servicios import cancelar_pedido_cliente, registrar_pedido_cliente
from apps.usuarios.models import Distrito, PerfilUsuario
from apps.usuarios.permisos import ADMINISTRADOR, EMPLEADO, REPARTIDOR
from apps.usuarios.servicios import crear_cliente_con_cuenta, obtener_rol

Usuario = get_user_model()
MARCADOR = "admin@mistianos.com"  # correo que indica que los datos ya se cargaron
# Usuarios del personal: el primero de cada rol tiene un nombre simple y los demás se numeran.
USUARIOS_PERSONAL = {ADMINISTRADOR: ("admin",), EMPLEADO: ("empleado", "empleado2"),
                     REPARTIDOR: ("repartidor", "repartidor2", "repartidor3")}
DOMINIO_EMPRESA = "mistianos.com"  # correos del personal
DOMINIOS_PERSONALES = ("gmail.com", "gmail.com", "gmail.com", "hotmail.com", "hotmail.com", "outlook.com")
# Nota: el sistema no envía correos; estas direcciones solo se muestran en pantalla.

# ------------------------------------------------------------------ catálogos ficticios
# S13, p. 24: tuplas inmutables con los datos base de la simulación.
NOMBRES_F = ("María", "Rosa", "Carmen", "Lucía", "Ana", "Patricia", "Milagros", "Diana", "Gabriela",
             "Valeria", "Fiorella", "Ximena", "Andrea", "Karina", "Sofía", "Daniela", "Claudia",
             "Jimena", "Silvia", "Gladys", "Mónica", "Roxana")
NOMBRES_M = ("José", "Luis", "Carlos", "Jorge", "Juan", "Miguel", "Diego", "Renzo", "Álvaro", "Jesús",
             "César", "Víctor", "Fernando", "Sebastián", "Gonzalo", "Raúl", "Edwin", "Wilber", "Percy",
             "Hugo", "Marco", "Rodrigo")
APELLIDOS = ("Quispe", "Mamani", "Huamán", "Flores", "Condori", "Chávez", "Rodríguez", "Gutiérrez",
             "Zegarra", "Valdivia", "Paredes", "Medina", "Delgado", "Cáceres", "Benavides", "Núñez",
             "Torres", "Salas", "Apaza", "Ccama", "Linares", "Málaga", "Pinto", "Rivera", "Begazo",
             "Cornejo", "Llerena", "Postigo", "Tejada", "Vizcarra")
CALLES = ("Av. Ejército", "Calle Mercaderes", "Av. Cayma", "Calle Jerusalén", "Av. Dolores",
          "Av. Lambramani", "Calle Santa Catalina", "Av. Venezuela", "Av. Goyeneche",
          "Calle Puente Bolognesi", "Av. Aviación", "Av. Pumacahua", "Calle Misti", "Av. Parra",
          "Av. Kennedy", "Calle Bolívar", "Av. Trinidad Morán", "Calle San Juan de Dios")
REFERENCIAS = ("frente al parque", "a media cuadra del mercado", "casa de dos pisos, portón negro",
               "edificio azul, dpto. 302", "al costado de la botica", "esquina con la iglesia", "")
# Distrito y peso: los clientes se concentran en los distritos cercanos a la tienda.
DISTRITOS = (("Yanahuara", 9), ("Cayma", 8), ("Arequipa (Cercado)", 8), ("José Luis Bustamante y Rivero", 7),
             ("Cerro Colorado", 6), ("Sachaca", 4), ("Paucarpata", 4), ("Miraflores", 3),
             ("Mariano Melgar", 3), ("Alto Selva Alegre", 3), ("Socabaya", 2), ("Jacobo Hunter", 2))
# Productos nuevos: (código, nombre, categoría, precio, descripción). Los 8 originales se conservan.
PRODUCTOS = (
    ("MIS-01", "Torta Selva Negra", "Tortas", "75.00", "Bizcocho de chocolate, guindas y crema chantilly. 12 porciones."),
    ("MIS-02", "Torta de zanahoria", "Tortas", "58.00", "Con nueces y frosting de queso crema. 10 porciones."),
    ("MIS-03", "Torta helada", "Tortas", "55.00", "Gelatina de fresa, bizcocho y crema. 12 porciones."),
    ("MIS-04", "Pie de limón", "Postres", "9.50", "Porción con merengue tostado y masa sablé."),
    ("MIS-05", "Queso helado arequipeño", "Postres", "7.00", "Receta tradicional con canela; vaso de 250 ml."),
    ("MIS-06", "Suspiro a la limeña", "Postres", "8.50", "Manjar blanco con merengue al oporto."),
    ("MIS-07", "Mini empanadas de carne", "Bocaditos", "3.50", "Masa hojaldrada; ideal para reuniones."),
    ("MIS-08", "Bocaditos de maracuyá", "Bocaditos", "2.80", "Tartaletas de mousse de maracuyá."),
    # Pasteles nuevos de la carta.
    ("MIS-09", "Torta de lúcuma", "Tortas", "68.00", "Bizcocho de vainilla con crema de lúcuma y manjar. 12 porciones."),
    ("MIS-10", "Torta red velvet", "Tortas", "72.00", "Capas rojas de cacao suave con frosting de queso crema. 12 porciones."),
    ("MIS-11", "Torta de fresa con chantilly", "Tortas", "64.00", "Fresas frescas, crema chantilly y bizcocho esponjoso. 12 porciones."),
    ("MIS-12", "Torta de maracuyá", "Tortas", "60.00", "Mousse de maracuyá sobre base de vainilla. 10 porciones."),
    ("MIS-13", "Torta de manjar blanco", "Tortas", "62.00", "Bizcocho húmedo relleno de manjar blanco casero. 12 porciones."),
    ("MIS-14", "Pionono de manjar", "Postres", "24.00", "Enrollado de bizcocho con manjar blanco, espolvoreado con azúcar."),
    ("MIS-15", "Pie de manzana", "Postres", "9.00", "Porción con manzana y canela en masa quebrada."),
    ("MIS-16", "Keke de naranja", "Postres", "18.00", "Keke casero con glaseado de naranja; molde de 20 cm."),
    ("MIS-17", "Chocotejas surtidas", "Bocaditos", "3.00", "Bombones rellenos de manjar con pecanas, pasas o higo."),
    ("MIS-18", "Bombas de crema", "Bocaditos", "2.50", "Masa choux rellena de crema pastelera."),
)
PROVEEDORES = (
    ("Molinos del Sur S.A.C.", "20455128734", "054 231457", "Harina, azúcar y fécula.", "ventas@molinosdelsur.com.pe"),
    ("Lácteos Characato E.I.R.L.", "20498762310", "054 448120", "Leche, mantequilla y queso crema.", "pedidos@lacteoscharacato.com.pe"),
    ("Avícola Santa Rita S.A.", "20412987651", "054 276903", "Huevos frescos.", "ventas@avicolasantarita.com.pe"),
    ("Distribuidora Cacao Andino S.A.C.", "20601348859", "01 7193320", "Cobertura y cacao en polvo.", "comercial@cacaoandino.com.pe"),
)
# Sabores por palabra del nombre del producto (S13, p. 24: tuplas de pares).
SABORES = (
    ("selva-negra", ("Guindas y chantilly", "Guindas y fudge")),
    ("red-velvet", ("Queso crema clásico", "Queso crema y frambuesa")),
    ("chocolate", ("Chocolate clásico", "Chocolate con manjar", "Chocolate con fudge")),
    ("vainilla", ("Vainilla con manjar", "Vainilla con fresa", "Vainilla con lúcuma")),
    ("lucuma", ("Lúcuma con manjar", "Lúcuma con chocolate")),
    ("fresa", ("Fresa y chantilly", "Fresa y crema pastelera")),
    ("frutos-rojos", ("Frutos rojos", "Frambuesa y arándanos")),
    ("maracuya", ("Maracuyá", "Maracuyá y mango")),
    ("manjar-blanco", ("Manjar clásico", "Manjar con nueces")),
    ("zanahoria", ("Con nueces", "Sin nueces")),
    ("cheesecake", ("Frambuesa", "Maracuyá", "Fresa")),
    ("brownie", ("Clásico", "Con nueces", "Con manjar")),
    ("chocoteja", ("Pecanas", "Pasas", "Higo", "Surtidas")),
    ("alfajor", ("Manjar", "Manjar y coco")),
    ("empanada", ("Carne", "Pollo", "Ají de gallina")),
    ("pie", ("Clásico",)),
)
# Tamaños por categoría: (nombre, porciones, factor sobre el precio base del producto).
TAMANOS_CATEGORIA = {
    "Tortas": (("Personal", "1 porción", Decimal("0.22")), ("20 cm", "12 a 15 porciones", Decimal("1")),
               ("24 cm", "20 a 22 porciones", Decimal("1.45"))),
    "Postres": (("Individual", "1 porción", Decimal("1")), ("Caja de 4", "4 porciones", Decimal("3.8")),
                ("Caja de 6", "6 porciones", Decimal("5.5"))),
    "Bocaditos": (("Unidad", "1 unidad", Decimal("1")), ("Docena", "12 unidades", Decimal("11")),
                  ("Ciento", "100 unidades", Decimal("80"))),
}
ENTEROS = ("pionono", "keke")  # postres que se venden enteros: mediano o grande
ETIQUETAS = {"queso-helado-arequipeno": "Clásico arequipeño", "torta-de-chocolate": "El más pedido",
             "chocotejas-surtidas": "Tradición peruana", "torta-red-velvet": "Nuevo", "torta-de-lucuma": "Nuevo"}
ALERGENOS = {"Tortas": "Gluten, huevo y lácteos", "Postres": "Huevo y lácteos; puede contener gluten",
             "Bocaditos": "Gluten, huevo y lácteos; puede contener frutos secos"}
OCASIONES_SOLICITUD = ("cumpleanos", "boda", "quince", "infantil", "baby", "aniversario", "corporativo")
RESPUESTAS = (
    "Hola, revisamos tu diseño. Incluye decoración en dos tonos y entrega a domicilio.",
    "¡Gracias por elegirnos! El precio incluye el topper y la caja de presentación.",
    "Podemos hacerlo tal como lo describes; la fecha está disponible.",
)

MENSAJES = (
    "Buenas tardes, ¿hacen tortas sin azúcar para diabéticos? Sería para el sábado.",
    "Quisiera cotizar 150 bocaditos surtidos para un bautizo el 14 del próximo mes.",
    "¿Hacen delivery a Characato? Mi dirección no aparece en la lista de distritos.",
    "Hola, ¿la torta Selva Negra se puede pedir con dedicatoria escrita?",
    "Mi pedido llegó un poco tarde pero la torta estaba buenísima. ¡Gracias!",
    "¿Tienen opciones sin gluten? Mi hija es celíaca.",
    "¿Atienden pedidos corporativos con factura? Somos una empresa en Cerro Colorado.",
    "Quisiera saber si el queso helado está disponible todo el año.",
    "¿Puedo recoger mi pedido después de las 8 p. m.?",
    "Hola, ¿cuántas porciones rinde la torta de vainilla?",
    "Necesito una torta de dos pisos para un matrimonio civil, ¿la hacen por encargo?",
    "Pagué con Yape pero no me llegó la confirmación, ¿pueden revisar el pedido?",
)
TARJETAS_PRUEBA = ("4111111111111111", "5555555555554444", "4012888888881881", "378282246310005")


class Command(BaseCommand):
    help = "Carga datos ficticios verosímiles: clientes, personal, productos y meses de pedidos."

    def add_arguments(self, parser):
        parser.add_argument("--clave", required=True, help="Contraseña de todas las cuentas creadas.")
        parser.add_argument("--clientes", type=int, default=40)
        parser.add_argument("--pedidos", type=int, default=260)
        parser.add_argument("--dias", type=int, default=120, help="Antigüedad del primer pedido.")
        parser.add_argument("--semilla", type=int, default=2026)

    def handle(self, *args, **o):
        try:
            validate_password(o["clave"])
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from None
        if Usuario.objects.filter(email__iexact=MARCADOR).exists():
            raise CommandError("Los datos de prueba ya están cargados en esta base.")
        ocupados = [u for nombres in USUARIOS_PERSONAL.values() for u in nombres if Usuario.objects.filter(username=u).exists()]
        if ocupados:
            raise CommandError(
                f"Ya existen los usuarios {', '.join(ocupados)} (por ejemplo, un superusuario «admin»). "
                "Use una base recién migrada o cambie el nombre de esas cuentas."
            )
        if not 1 <= o["clientes"] <= 500 or not 1 <= o["pedidos"] <= 3000 or not 7 <= o["dias"] <= 730:
            raise CommandError("Use de 1 a 500 clientes, de 1 a 3000 pedidos y de 7 a 730 días.")
        self.azar = random.Random(o["semilla"])  # misma semilla, mismos datos
        self.correos = set()
        self.usados = {("Patricia", "Valdivia")}  # reservado para la administradora
        self.clave = o["clave"]
        self.ahora = timezone.localtime()
        call_command("cargar_demo", stdout=open(os.devnull, "w"))  # productos originales, si faltan
        with transaction.atomic():
            self.personal()
            self.catalogo()
            self.clientes(o["clientes"], o["dias"])
            self.promociones()
            self.simular(o["pedidos"], o["dias"])
            self.mensajes(o["dias"])
            self.solicitudes()
            self.alertas_vigentes()
        self.stdout.write(self.style.SUCCESS(
            f"Listo: {Pedido.objects.count()} pedidos, {Cliente.objects.count()} clientes, "
            f"{Entrega.objects.count()} entregas, {MovimientoInventario.objects.count()} movimientos."
        ))

    # ------------------------------------------------------------------ utilidades
    def persona(self):
        """Nombre completo al azar y sin repetir; devuelve (nombres, apellidos)."""
        while True:
            nombres = self.azar.choice(NOMBRES_F + NOMBRES_M)
            if self.azar.random() < 0.3:  # algunos tienen segundo nombre
                segundo = self.azar.choice(NOMBRES_F if nombres in NOMBRES_F else NOMBRES_M)
                nombres += "" if segundo == nombres else " " + segundo
            apellidos = " ".join(self.azar.sample(APELLIDOS, 2))  # dos apellidos distintos
            # S13, p. 21 y S14, p. 13: conjunto de tuplas ya usadas (pertenencia con `in`).
            if (nombres.split()[0], apellidos.split()[0]) not in self.usados:
                self.usados.add((nombres.split()[0], apellidos.split()[0]))
                return nombres, apellidos

    def celular(self):
        return "9" + "".join(str(self.azar.randint(0, 9)) for _ in range(8))

    def dni(self):
        while True:
            valor = str(self.azar.randint(40000000, 79999999))
            if not PerfilUsuario.objects.filter(dni=valor).exists():
                return valor

    @staticmethod
    def sin_tildes(texto):
        """S12, p. 16: replace con zip de pares (á→a, ñ→n…)."""
        for a, b in zip("áéíóúñÁÉÍÓÚÑ", "aeiounAEIOUN"):
            texto = texto.replace(a, b)
        return texto

    def correo_personal(self, nombres, apellidos):
        """Correo con un formato típico (maria.quispe, mquispe87, maria_quispe…) que no se repite."""
        n = self.sin_tildes(nombres.split()[0]).lower()
        a = self.sin_tildes(apellidos.split()[0]).lower()
        a2 = self.sin_tildes(apellidos.split()[-1]).lower()
        formatos = (f"{n}.{a}", f"{n[0]}{a}{self.azar.randint(70, 99)}", f"{n}_{a}{a2[0]}",
                    f"{n}{a}{self.azar.randint(1, 30)}", f"{n}.{a}.{a2}")
        while True:
            correo = f"{self.azar.choice(formatos)}@{self.azar.choice(DOMINIOS_PERSONALES)}"
            if correo not in self.correos and not Usuario.objects.filter(email__iexact=correo).exists():
                self.correos.add(correo)
                return correo

    def usuario_libre(self, nombres, apellidos):
        """S12, pp. 15-18: arma el usuario con slicing, lower y replace (maria.quispe)."""
        base = self.sin_tildes(f"{nombres.split()[0]}.{apellidos.split()[0]}").lower()
        candidato, n = base, 1
        while Usuario.objects.filter(username=candidato).exists():
            n += 1
            candidato = f"{base}{n}"
        return candidato

    def direccion(self):
        ref = self.azar.choice(REFERENCIAS)
        return f"{self.azar.choice(CALLES)} {self.azar.randint(100, 1999)}" + (f", {ref}" if ref else "")

    def distrito(self):
        nombres, pesos = zip(*DISTRITOS)
        return Distrito.objects.get(nombre=self.azar.choices(nombres, weights=pesos)[0])

    def cuenta_personal(self, usuario, rol, salario, nombres=None):
        nombres, apellidos = nombres or self.persona()
        cuenta = Usuario.objects.create_user(
            usuario, email=f"{usuario}@{DOMINIO_EMPRESA}", password=self.clave, first_name=nombres,
            last_name=apellidos, is_staff=rol in (EMPLEADO, ADMINISTRADOR),
        )
        PerfilUsuario.objects.create(
            usuario=cuenta, rol=obtener_rol(rol), dni=self.dni(), telefono=self.celular(),
            genero="F" if nombres.split()[0] in NOMBRES_F else "M", edad=self.azar.randint(21, 52),
            salario=Decimal(salario),
        )
        return cuenta

    # ------------------------------------------------------------------ etapas
    def personal(self):
        self.admin = self.cuenta_personal("admin", ADMINISTRADOR, "3200.00", ("Patricia", "Valdivia Begazo"))
        # Superusuario: también entra a la Administración de Django del proyecto original.
        Usuario.objects.filter(pk=self.admin.pk).update(is_superuser=True)
        self.empleados = [self.cuenta_personal(u, EMPLEADO, s, self.persona())
                          for u, s in zip(USUARIOS_PERSONAL[EMPLEADO], ("1450.00", "1380.00"))]
        self.repartidores = [self.cuenta_personal(u, REPARTIDOR, "1130.00", self.persona())
                             for u in USUARIOS_PERSONAL[REPARTIDOR]]
        self.placas = {r.pk: f"{self.azar.choice('VW')}{self.azar.randint(1, 9)}{self.azar.choice('ABCDEFG')}-{self.azar.randint(100, 999)}"
                       for r in self.repartidores}
        self.stdout.write(f"Personal: 1 administradora, {len(self.empleados)} empleados y {len(self.repartidores)} repartidores.")

    def catalogo(self):
        for codigo, nombre, categoria, precio, descripcion in PRODUCTOS:
            Producto.objects.get_or_create(codigo=codigo, defaults={
                "nombre": nombre, "categoria": Categoria.objects.get_or_create(nombre=categoria)[0],
                "precio": Decimal(precio), "stock": 0, "descripcion": descripcion,
            })
        proveedores = [Proveedor.objects.get_or_create(nombre=n, defaults={
            "ruc": r, "telefono": t, "email": e, "direccion": d,
        })[0] for n, r, t, d, e in PROVEEDORES]
        # S14, p. 16: diccionario categoría → (mínimo, tamaño de lote de producción).
        self.politica = {"Tortas": (2, (4, 8)), "Postres": (6, (15, 30)), "Bocaditos": (24, (60, 120))}
        for p in Producto.objects.select_related("categoria"):
            minimo = self.politica.get(p.categoria.nombre, (3, (10, 20)))[0]
            Inventario.objects.update_or_create(producto=p, defaults={
                "proveedor": self.azar.choice(proveedores), "stock_minimo": minimo})
        self.fichas()
        self.productos = list(Producto.objects.filter(activo=True).select_related("categoria", "ficha"))
        # Popularidad: las tortas y los alfajores se piden más (pesos para random.choices).
        self.popularidad = [self.azar.uniform(0.6, 1.6) * (1.8 if p.categoria.nombre == "Tortas" else 1) for p in self.productos]

    @staticmethod
    def medio_sol(valor):
        """Redondea al medio sol más cercano (precios de vitrina: 68.00, 68.50…)."""
        return (Decimal(valor) * 2).quantize(Decimal("1")) / 2

    def fichas(self):
        """Ficha, tamaños con precio y sabores de cada producto, según su nombre y categoría."""
        from django.utils.text import slugify

        for producto in Producto.objects.select_related("categoria"):
            clave = slugify(producto.nombre)
            categoria = producto.categoria.nombre
            ficha, _ = FichaProducto.objects.get_or_create(producto=producto, defaults={
                "etiqueta": ETIQUETAS.get(clave, "Nuevo" if producto.codigo >= "MIS-09" else ""),
                "alergenos": ALERGENOS.get(categoria, "") + (" y frutos secos" if "nuez" in producto.descripcion.lower() or "pecana" in producto.descripcion.lower() else ""),
                "ingredientes": producto.descripcion,
            })
            if any(palabra in clave for palabra in ENTEROS):
                tamanos = (("Mediano", "8 porciones", Decimal("1")), ("Grande", "12 porciones", Decimal("1.5")))
            else:
                tamanos = TAMANOS_CATEGORIA.get(categoria, ())
            for orden, (nombre, porciones, factor) in enumerate(tamanos):
                Presentacion.objects.get_or_create(ficha=ficha, nombre=nombre, defaults={
                    "porciones": porciones, "precio": self.medio_sol(producto.precio * factor), "orden": orden})
            # El primer conjunto de sabores cuyo término aparece en el nombre (S14, p. 22: next).
            sabores = next((lista for termino, lista in SABORES if termino in clave), ())
            for nombre in sabores:
                Sabor.objects.get_or_create(ficha=ficha, nombre=nombre)

    def clientes(self, cantidad, dias):
        self.cuentas = []
        for _ in range(cantidad):
            nombres, apellidos = self.persona()
            usuario = self.usuario_libre(nombres, apellidos)
            cuenta = crear_cliente_con_cuenta({
                "usuario": usuario, "correo": self.correo_personal(nombres, apellidos), "password1": self.clave,
                "nombres": nombres, "apellidos": apellidos, "telefono": self.celular(),
                "direccion": self.direccion(), "distrito": self.distrito(),
            })
            alta = self.ahora - timedelta(days=self.azar.randint(dias, dias + 200), hours=self.azar.randint(0, 23))
            Usuario.objects.filter(pk=cuenta.pk).update(date_joined=alta)
            self.cuentas.append(cuenta)
        # Clientes que solo llaman por teléfono (sin cuenta): los registra el personal.
        self.telefonicos = []
        for _ in range(max(cantidad // 4, 1)):
            nombres, apellidos = self.persona()
            self.telefonicos.append(Cliente.objects.create(
                nombres=nombres, apellidos=apellidos, telefono=self.celular(), direccion=self.direccion()))
        # Clientes frecuentes: unos pocos concentran muchos pedidos (más realista).
        self.peso_clientes = [self.azar.paretovariate(1.4) for _ in self.cuentas]
        self.stdout.write(f"Clientes: {len(self.cuentas)} con cuenta y {len(self.telefonicos)} por teléfono.")

    def promociones(self):
        hoy = self.ahora.date()
        datos = (
            ("BIENVENIDA10", "Bienvenida a la tienda en línea", "10", -400, 365),
            ("DULCEFIN15", "Fin de semana dulce", "15", -60, 30),
            ("NAVIDAD20", "Campaña navideña", "20", 2, 40),
            ("MADRE12", "Día de la Madre", "12", -210, -195),
        )
        for codigo, nombre, descuento, ini, fin in datos:
            Promocion.objects.get_or_create(codigo=codigo, defaults={
                "nombre": nombre, "descuento": Decimal(descuento),
                "fecha_inicio": hoy + timedelta(days=ini), "fecha_fin": hoy + timedelta(days=fin)})
        self.codigos = [p.codigo for p in Promocion.objects.all() if p.vigente(hoy)]

    def momento(self, dias):
        """Fecha y hora de un pedido: más fines de semana, de 9 a 21 h, picos al mediodía y la tarde."""
        while True:
            dia = self.ahora.date() - timedelta(days=self.azar.randint(0, dias))
            peso = 1.7 if dia.weekday() >= 5 else 1.0
            if self.azar.random() < peso / 1.7:
                break
        hora = self.azar.choices(range(9, 21), weights=(2, 3, 5, 6, 5, 4, 4, 5, 7, 8, 6, 3))[0]
        instante = timezone.make_aware(datetime.combine(dia, time(hora, self.azar.randint(0, 59))))
        return min(instante, self.ahora - timedelta(minutes=self.azar.randint(5, 90)))

    def lineas(self):
        """Productos del pedido con cantidad, tamaño, sabor y dedicatoria verosímiles.

        Devuelve (pares, opciones): pares (id, cantidad) y {id: {presentacion, sabor, dedicatoria}}.
        """
        elegidos = self.azar.choices(self.productos, weights=self.popularidad, k=self.azar.choices((1, 2, 3, 4), weights=(45, 33, 15, 7))[0])
        lineas, opciones = {}, {}
        for p in elegidos:
            ficha = getattr(p, "ficha", None)
            tamanos = list(ficha.presentaciones.all()) if ficha else []
            sabores = [s.nombre for s in ficha.sabores.all()] if ficha else []
            tamano = None
            if tamanos:
                # S12, pp. 23-24: los pesos de cada tamaño dependen de la categoría.
                match p.categoria.nombre:
                    case "Tortas":
                        pesos = (15, 60, 25)
                    case "Bocaditos":
                        pesos = (30, 50, 20)
                    case _:
                        pesos = (60, 25, 15)
                tamano = self.azar.choices(tamanos, weights=pesos[: len(tamanos)])[0]
            if tamano and tamano.nombre in ("Unidad", "Individual", "Personal"):
                cantidad = self.azar.choice((2, 3, 4, 6, 6, 12)) if p.categoria.nombre == "Bocaditos" else self.azar.randint(1, 4)
            else:
                cantidad = self.azar.choices((1, 2), weights=(85, 15))[0]
            lineas[p.pk] = cantidad
            dedicatoria = ""
            if p.categoria.nombre == "Tortas" and self.azar.random() < 0.4:
                dedicatoria = self.azar.choice(("¡Feliz cumpleaños!", "Feliz aniversario", "¡Felicidades, mamá!", "Bienvenido, bebé", "Feliz día, papá"))
            opciones[p.pk] = {"presentacion": tamano.pk if tamano else None,
                              "sabor": self.azar.choice(sabores) if sabores else "", "dedicatoria": dedicatoria}
        return sorted(lineas.items()), opciones

    def reponer(self, lineas, cuando):
        """Producción del día: si falta stock, un empleado registra una entrada temprano."""
        for producto_id, cantidad in lineas:
            producto = Producto.objects.select_related("categoria").get(pk=producto_id)
            if producto.stock >= cantidad + 1:
                continue
            lote = self.azar.randint(*self.politica.get(producto.categoria.nombre, (3, (10, 20)))[1])
            mov = registrar_movimiento(usuario=self.azar.choice(self.empleados), producto_id=producto_id,
                                       tipo="entrada", cantidad=max(lote, cantidad + 2), motivo="Producción del día")
            temprano = cuando.replace(hour=6, minute=self.azar.randint(30, 59))
            MovimientoInventario.objects.filter(pk=mov.pk).update(fecha=min(temprano, cuando - timedelta(minutes=20)))

    def datos_pago(self, metodo, total):
        match metodo:
            case "tarjeta":
                return {"numero_tarjeta": self.azar.choice(TARJETAS_PRUEBA), "vencimiento": f"{self.azar.randint(1, 12):02d}/{self.ahora.year % 100 + 2}", "cvv": "123"}
            case "yape":
                return {"celular": self.celular(), "operacion": str(self.azar.randint(10000000, 99999999))}
            case _:
                # Paga con el billete inmediato superior; con montos grandes, el monto exacto.
                billete = next((b for b in (10, 20, 50, 100, 200) if b >= total), None)
                return {"paga_con": Decimal(billete) if billete and self.azar.random() < 0.7 else None}

    def simular(self, cantidad, dias):
        """Crea los pedidos en orden cronológico y los lleva hasta su estado final."""
        momentos = sorted(self.momento(dias) for _ in range(cantidad))
        usados_bienvenida = set()
        for n, cuando in enumerate(momentos, 1):
            edad = self.ahora - cuando
            lineas, opciones = self.lineas()
            self.reponer(lineas, cuando)
            if self.azar.random() < 0.15:  # pedido telefónico registrado por el personal
                pedido = registrar_pedido(usuario=self.azar.choice(self.empleados), cliente_id=self.azar.choice(self.telefonicos).pk,
                                          lineas=lineas, token=uuid.uuid4(), observaciones=self.azar.choice(("", "", "Recoge en tienda", "Con velas")))
            else:
                cuenta = self.azar.choices(self.cuentas, weights=self.peso_clientes)[0]
                perfil = cuenta.perfil
                tipo = "delivery" if self.azar.random() < 0.7 else "recojo"
                metodo = self.azar.choices(("yape", "efectivo", "tarjeta"), weights=(50, 25, 25))[0]
                codigo = ""
                if cuenta.pk not in usados_bienvenida and "BIENVENIDA10" in self.codigos and self.azar.random() < 0.5:
                    codigo = "BIENVENIDA10"
                elif self.codigos and self.azar.random() < 0.1:
                    codigo = self.azar.choice(self.codigos)
                total = sum(
                    (Presentacion.objects.get(pk=opciones[p]["presentacion"]).precio if opciones[p]["presentacion"]
                     else Producto.objects.get(pk=p).precio) * c
                    for p, c in lineas
                )
                pedido = registrar_pedido_cliente(
                    usuario=cuenta, lineas=lineas, token=uuid.uuid4(), metodo_pago=metodo,
                    datos_pago=self.datos_pago(metodo, total), tipo_entrega=tipo,
                    direccion=perfil.cliente.direccion, distrito=perfil.distrito, codigo_promocion=codigo, opciones=opciones,
                    observaciones=self.azar.choice(("", "", "", "Dedicatoria: ¡Feliz cumpleaños!", "Tocar el timbre dos veces", "Sin nueces, por favor")))
                usados_bienvenida.add(cuenta.pk)
            self.avanzar(pedido, edad)
            self.fechar(pedido, cuando)
            if n % 50 == 0:
                self.stdout.write(f"  {n} pedidos simulados…")

    def avanzar(self, pedido, edad):
        """Lleva el pedido a un estado coherente con su antigüedad."""
        empleado = self.azar.choice(self.empleados)
        info = getattr(pedido, "info", None)
        reciente = edad < timedelta(hours=30)
        if self.azar.random() < 0.07 and not reciente:  # cancelados
            if info and self.azar.random() < 0.5:
                cancelar_pedido_cliente(usuario=pedido.creado_por, pedido_id=pedido.pk)
            else:
                cambiar_estado(usuario=empleado, pedido_id=pedido.pk, nuevo_estado="cancelado")
            return
        if reciente:
            # S13, p. 11: los pedidos del último día quedan repartidos en estados intermedios.
            meta = self.azar.choices(("pendiente", "confirmado", "en_preparacion", "en_camino"), weights=(3, 3, 2, 2))[0]
        else:
            meta = "entregado"
        if meta == "pendiente":
            return
        cambiar_estado(usuario=empleado, pedido_id=pedido.pk, nuevo_estado="confirmado")
        if meta == "confirmado":
            return
        if info is None or info.tipo_entrega == "recojo":
            cambiar_estado(usuario=empleado, pedido_id=pedido.pk, nuevo_estado="en_preparacion")
            if meta == "entregado":
                cambiar_estado(usuario=empleado, pedido_id=pedido.pk, nuevo_estado="entregado")
            return
        libres = [r for r in self.repartidores if not Entrega.objects.filter(repartidor=r, estado__in=Entrega.EN_CURSO).exists()]
        if not libres:
            return  # sin repartidor libre: el pedido espera confirmado (flujo alternativo de CU08)
        repartidor = self.azar.choice(libres)
        entrega = asignar_entrega(usuario=self.admin, pedido_id=pedido.pk, repartidor=repartidor,
                                  placa=self.placas[repartidor.pk], tiempo_estimado=info.tiempo_estimado)
        if meta == "en_preparacion":
            return
        iniciar_ruta(usuario=repartidor, entrega_id=entrega.pk)
        if meta == "en_camino":
            return
        if self.azar.random() < 0.05:  # incidencia y reprogramación con otro repartidor
            reportar_incidencia(usuario=repartidor, entrega_id=entrega.pk,
                                motivo=self.azar.choice(("Cliente ausente", "Dirección incompleta", "No contesta el celular")))
            otro = self.azar.choice([r for r in self.repartidores if r != repartidor])
            entrega = asignar_entrega(usuario=self.admin, pedido_id=pedido.pk, repartidor=otro, placa=self.placas[otro.pk], tiempo_estimado=info.tiempo_estimado)
            iniciar_ruta(usuario=otro, entrega_id=entrega.pk)
            repartidor = otro
        confirmar_entrega(usuario=repartidor, entrega_id=entrega.pk)

    def fechar(self, pedido, cuando):
        """Reemplaza las fechas «ahora» por una línea de tiempo verosímil a partir de `cuando`."""
        Pedido.objects.filter(pk=pedido.pk).update(fecha=cuando)
        instante = cuando
        marcas = []
        for h in HistorialEstadoPedido.objects.filter(pedido=pedido).order_by("pk"):
            # Minutos típicos entre estados: confirmar 3-25, preparar 10-40, entregar 20-60.
            match h.estado_actual:
                case "pendiente":
                    paso = 0
                case "confirmado":
                    paso = self.azar.randint(3, 25)
                case "en_preparacion":
                    paso = self.azar.randint(10, 40)
                case _:
                    paso = self.azar.randint(20, 60)
            instante = min(instante + timedelta(minutes=paso), self.ahora)
            HistorialEstadoPedido.objects.filter(pk=h.pk).update(fecha=instante)
            marcas.append((h.estado_actual, instante))
        estados = dict(marcas)
        entrega = Entrega.objects.filter(pedido=pedido).first()
        if entrega:
            asignada = estados.get("en_preparacion", cuando + timedelta(minutes=15))
            salida = llegada = None
            if entrega.fecha_salida:
                salida = min(asignada + timedelta(minutes=self.azar.randint(8, 25)), self.ahora)
            if entrega.fecha_llegada:
                llegada = min(salida + timedelta(minutes=round(entrega.tiempo_estimado * self.azar.uniform(0.55, 1.35))), self.ahora)
                HistorialEstadoPedido.objects.filter(pedido=pedido, estado_actual="entregado").update(fecha=llegada)
                estados["entregado"] = llegada
            Entrega.objects.filter(pk=entrega.pk).update(fecha_asignacion=asignada, fecha_salida=salida, fecha_llegada=llegada)
        final = max(estados.values(), default=cuando)
        MovimientoInventario.objects.filter(pedido=pedido, tipo="venta").update(fecha=cuando)
        MovimientoInventario.objects.filter(pedido=pedido, tipo="devolucion").update(fecha=estados.get("cancelado", final))
        # Los avisos toman la hora del cambio que los originó; los de más de 2 días ya se leyeron.
        avisos = list(Notificacion.objects.filter(pedido=pedido).order_by("pk"))
        for i, aviso in enumerate(avisos):
            fecha = min(cuando + (final - cuando) * (i / max(len(avisos) - 1, 1)), self.ahora)
            Notificacion.objects.filter(pk=aviso.pk).update(fecha=fecha, leida=self.ahora - fecha > timedelta(days=2))

    def solicitudes(self, cantidad=10):
        """Tortas personalizadas en distintos estados: recibidas, cotizadas, aceptadas y rechazadas."""
        from apps.tienda import funciones as f

        estados = ("nueva", "nueva", "nueva", "cotizada", "cotizada", "aceptada", "aceptada", "aceptada", "rechazada", "aceptada")
        for numero in range(cantidad):
            cuenta = self.azar.choice(self.cuentas)
            tamano = self.azar.choice([c for c, _, _ in f.TAMANOS])
            bizcocho, relleno, cobertura = (self.azar.choice([c for c, _, _ in tabla]) for tabla in (f.BIZCOCHOS, f.RELLENOS, f.COBERTURAS))
            extras = self.azar.sample([c for c, _, _ in f.EXTRAS], k=self.azar.randint(0, 2))
            estimado = f.estimar_personalizada(tamano, bizcocho, relleno, cobertura, extras)
            estado = estados[numero % len(estados)]
            creada = self.ahora - timedelta(days=self.azar.randint(1, 25), hours=self.azar.randint(0, 9))
            solicitud = SolicitudPersonalizada.objects.create(
                usuario=cuenta, nombre=cuenta.get_full_name(), telefono=cuenta.perfil.telefono, correo=cuenta.email,
                ocasion=self.azar.choice(OCASIONES_SOLICITUD),
                fecha_evento=self.ahora.date() + timedelta(days=self.azar.randint(4, 45)),
                tamano=tamano, bizcocho=bizcocho, relleno=relleno, cobertura=cobertura, extras=extras,
                colores=self.azar.choice(("Rosa pastel y dorado", "Azul y blanco", "Temática de jardín", "Tonos tierra", "Negro y dorado", "")),
                dedicatoria=self.azar.choice(("¡Feliz cumpleaños!", "Felices 15", "Ana y Luis", "")),
                detalles=self.azar.choice(("Sin nueces, por favor.", "Entrega a las 4 p. m.", "Con flores naturales en la base.", "")),
                precio_estimado=estimado, estado=estado,
                precio_cotizado=self.medio_sol(estimado * Decimal(self.azar.choice(("1.00", "1.05", "1.10")))) if estado != "nueva" else None,
                respuesta=self.azar.choice(RESPUESTAS) if estado != "nueva" else "",
            )
            SolicitudPersonalizada.objects.filter(pk=solicitud.pk).update(creada=creada)

    def alertas_vigentes(self):
        """Las alertas de stock de la simulación se dan por leídas; se avisa solo lo que hoy falta."""
        Notificacion.objects.filter(pedido=None, mensaje__startswith="Reponer").update(leida=True)
        for producto in Producto.objects.filter(activo=True):
            revisar_stock_bajo(producto)

    def mensajes(self, dias):
        for texto in self.azar.sample(MENSAJES, k=len(MENSAJES)):
            nombres, apellidos = self.persona()
            motivo = ("pedido" if any(p in texto.lower() for p in ("cotizar", "torta de dos", "corporativos", "por encargo")) else
                      "entrega" if "pedido" in texto.lower() or "yape" in texto.lower() else "consulta")
            m = MensajeContacto.objects.create(nombre=f"{nombres} {apellidos}", correo=self.correo_personal(nombres, apellidos),
                                               telefono=self.celular() if self.azar.random() < 0.6 else "", motivo=motivo, asunto=texto)
            fecha = self.ahora - timedelta(days=self.azar.randint(0, dias), hours=self.azar.randint(0, 10))
            MensajeContacto.objects.filter(pk=m.pk).update(fecha=fecha, atendido=self.ahora - fecha > timedelta(days=5))
