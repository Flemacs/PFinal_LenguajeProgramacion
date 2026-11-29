"""Pruebas de la tienda en línea. Autor: Emerson Flores Calsina."""

import uuid
from datetime import date
from decimal import Decimal

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from apps.catalogo.models import Categoria, Producto
from apps.pedidos.models import Pedido
from . import fabricas
from .funciones import (
    LineaCarrito,
    armar_boleta,
    desglosar_igv,
    luhn_valido,
    normalizar_codigo,
    tiempo_estimado,
    validar_pago,
    vencimiento_valido,
)
from .logica import sugerir_alternativas
from .models import HistorialEstadoPedido, MensajeContacto, Notificacion
from .servicios import avanzar_pedido, cancelar_pedido_cliente


class FuncionesPurasTests(SimpleTestCase):
    def test_luhn_y_vencimiento(self):
        self.assertTrue(luhn_valido("4111 1111 1111 1111"))
        self.assertFalse(luhn_valido("4111 1111 1111 1112"))
        self.assertFalse(luhn_valido("1234"))
        hoy = date(2026, 11, 28)
        self.assertTrue(vencimiento_valido("11/26", hoy))
        self.assertFalse(vencimiento_valido("10/26", hoy))
        self.assertFalse(vencimiento_valido("13/30", hoy))

    def test_validar_pago_por_metodo(self):
        hoy = date(2026, 11, 28)
        tarjeta = {"numero_tarjeta": "4111111111111111", "vencimiento": "12/29", "cvv": "123"}
        pago = validar_pago("tarjeta", tarjeta, Decimal("50"), hoy)
        self.assertTrue(pago.valido)
        self.assertEqual(pago.referencia, "Tarjeta ••••••••••••1111")
        self.assertFalse(validar_pago("tarjeta", {**tarjeta, "cvv": "1"}, 50, hoy).valido)
        self.assertFalse(validar_pago("yape", {"celular": "812345678", "operacion": "123456"}, 50).valido)
        self.assertFalse(validar_pago("yape", {"celular": "987654321", "operacion": "12"}, 50).valido)
        yape = validar_pago("yape", {"celular": "987 654 321", "operacion": "04512398"}, 50)
        self.assertEqual(yape.referencia, "Yape ••••••321 · op. 04512398")
        self.assertFalse(validar_pago("plin", {"celular": "987654321"}, 50).valido)  # ya no se acepta
        efectivo = validar_pago("efectivo", {"paga_con": Decimal("100")}, Decimal("62.50"))
        self.assertEqual(efectivo.vuelto, Decimal("37.50"))
        self.assertFalse(validar_pago("efectivo", {"paga_con": Decimal("20")}, 50).valido)
        self.assertFalse(validar_pago("bitcoin", {}, 50).valido)

    def test_importes_boleta(self):
        self.assertEqual(desglosar_igv(Decimal("118.00")), (Decimal("100.00"), Decimal("18.00")))
        lineas = [LineaCarrito("A", 2, Decimal("50.00")), LineaCarrito("B", 1, Decimal("18.00"))]
        boleta = armar_boleta("B001-000001", lineas, Decimal("6.80"))
        self.assertEqual((boleta.bruto, boleta.descuento, boleta.total), (Decimal("68.00"), Decimal("6.80"), Decimal("61.20")))
        self.assertEqual(boleta.subtotal + boleta.igv, boleta.total)

    def test_textos_y_tiempos(self):
        self.assertEqual(normalizar_codigo(" verano 10 "), "VERANO10")
        self.assertEqual(tiempo_estimado("recojo", 5), 30)
        self.assertEqual(tiempo_estimado("delivery", 1), 45)
        self.assertEqual(tiempo_estimado("delivery", 100), 120)

    def test_alternativas_datalog(self):
        registros = [
            {"id": 1, "activo": True, "stock": 0, "categoria": 7},
            {"id": 2, "activo": True, "stock": 4, "categoria": 7},
            {"id": 3, "activo": False, "stock": 9, "categoria": 7},
            {"id": 4, "activo": True, "stock": 9, "categoria": 8},
        ]
        self.assertEqual(sugerir_alternativas(registros, 1), [2])
        self.assertEqual(sugerir_alternativas([], 1), [])


class CarritoYCompraTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.torta = fabricas.producto(stock=5)
        cls.postre = fabricas.producto("P-2", "Postre", "10.00", 3, Categoria.objects.create(nombre="Postres"))
        cls.usuario = fabricas.cliente()

    def setUp(self):
        self.client.force_login(self.usuario)

    def agregar(self, producto, cantidad):
        return self.client.post(reverse("tienda:carrito_agregar"), {"producto": producto.pk, "cantidad": cantidad})

    def pagar(self, **cambios):
        datos = {
            "tipo_entrega": "delivery",
            "direccion": "Calle 1",
            "distrito": fabricas.distrito().pk,
            "metodo_pago": "yape",
            "celular": "987654321",
            "operacion": "04512398",
            "token": str(uuid.uuid4()),
            "accion": "confirmar",
        }
        datos.update(cambios)
        return self.client.post(reverse("tienda:checkout"), datos), datos

    def test_carrito_respeta_stock(self):
        self.agregar(self.torta, 3)
        self.agregar(self.torta, 3)  # 6 > 5: se rechaza y queda en 3
        self.assertEqual(self.client.session["carrito"][str(self.torta.pk)]["c"], 3)
        self.agregar(self.torta, "abc")
        self.client.post(reverse("tienda:carrito_actualizar"), {"producto": self.torta.pk, "cantidad": 5})
        self.assertEqual(self.client.session["carrito"][str(self.torta.pk)]["c"], 5)
        self.assertContains(self.client.get(reverse("tienda:carrito")), "S/ 250.00")

    def test_compra_completa_cu01(self):
        fabricas.promocion("BIEN10")
        self.agregar(self.torta, 2)
        self.agregar(self.postre, 1)
        respuesta, _ = self.pagar(codigo_promocion="bien 10")
        pedido = Pedido.objects.get()
        self.assertRedirects(respuesta, reverse("tienda:pedido", args=[pedido.pk]))
        self.torta.refresh_from_db()
        self.postre.refresh_from_db()
        self.assertEqual((self.torta.stock, self.postre.stock), (3, 2))
        self.assertEqual(pedido.info.descuento, Decimal("11.00"))  # 10 % de 110
        self.assertEqual(pedido.info.referencia_pago, "Yape ••••••321 · op. 04512398")
        self.assertEqual(pedido.creado_por, self.usuario)
        self.assertEqual(list(pedido.historial.values_list("estado_actual", flat=True)), ["pendiente"])
        self.assertTrue(Notificacion.objects.filter(usuario=self.usuario, pedido=pedido).exists())
        self.assertNotIn("carrito", {k: v for k, v in self.client.session.items() if v})
        detalle = self.client.get(reverse("tienda:pedido", args=[pedido.pk]))
        self.assertContains(detalle, "Total pagado")
        self.assertContains(self.client.get(reverse("tienda:boleta", args=[pedido.pk])), "B001-")

    def test_doble_envio_crea_un_solo_pedido(self):
        self.agregar(self.torta, 1)
        _, datos = self.pagar()
        self.agregar(self.torta, 1)  # el carrito se vació; se vuelve a llenar igual
        self.client.post(reverse("tienda:checkout"), datos)
        self.assertEqual(Pedido.objects.count(), 1)

    def test_pago_invalido_no_reserva_stock(self):
        self.agregar(self.torta, 2)
        respuesta, _ = self.pagar(metodo_pago="tarjeta", numero_tarjeta="4111111111111112", vencimiento="12/30", cvv="123")
        self.assertContains(respuesta, "número de tarjeta no es válido")
        self.assertEqual(Pedido.objects.count(), 0)
        self.torta.refresh_from_db()
        self.assertEqual(self.torta.stock, 5)

    def test_delivery_exige_direccion_y_promocion_vencida(self):
        self.agregar(self.torta, 1)
        respuesta, _ = self.pagar(direccion="", distrito="")
        self.assertIn("direccion", respuesta.context["form"].errors)
        fabricas.promocion("VIEJA", activa=False)
        respuesta, _ = self.pagar(codigo_promocion="VIEJA")
        self.assertIn("codigo_promocion", respuesta.context["form"].errors)
        self.assertEqual(Pedido.objects.count(), 0)

    def test_stock_insuficiente_sugiere_alternativas(self):
        otra = fabricas.producto("P-3", "Torta de vainilla", "40.00", 6)
        self.agregar(self.torta, 5)
        Producto.objects.filter(pk=self.torta.pk).update(stock=2)  # otro cliente compró antes
        respuesta = self.client.get(reverse("tienda:carrito"))
        self.assertContains(respuesta, "Solo quedan 2 unidades")
        self.assertContains(respuesta, otra.nombre)
        self.assertRedirects(self.client.get(reverse("tienda:checkout")), reverse("tienda:carrito"))

    def test_acceso_al_pago(self):
        self.client.logout()
        url = reverse("tienda:checkout")
        self.assertRedirects(self.client.get(url), f"{reverse('usuarios:ingresar')}?next={url}")
        self.client.force_login(fabricas.empleado())
        self.assertEqual(self.client.get(url).status_code, 403)


class SeguimientoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.torta = fabricas.producto(stock=5)
        cls.usuario = fabricas.cliente()
        cls.otro = fabricas.cliente("cliente2")

    def test_historial_y_notificacion_al_cambiar_estado_desde_gestion(self):
        pedido = fabricas.pedido_cliente(self.usuario, [(self.torta.pk, 1)])
        self.client.force_login(fabricas.empleado())
        self.client.post(reverse("pedido_detalle", args=[pedido.pk]), {"estado": "confirmado"})
        estados = list(HistorialEstadoPedido.objects.filter(pedido=pedido).values_list("estado_anterior", "estado_actual"))
        self.assertEqual(estados, [("", "pendiente"), ("pendiente", "confirmado")])
        self.assertTrue(Notificacion.objects.filter(usuario=self.usuario, mensaje__contains="confirmado").exists())

    def test_cliente_cancela_solo_pendientes_y_repone_stock(self):
        pedido = fabricas.pedido_cliente(self.usuario, [(self.torta.pk, 2)])
        cancelar_pedido_cliente(usuario=self.usuario, pedido_id=pedido.pk)
        self.torta.refresh_from_db()
        self.assertEqual(self.torta.stock, 5)
        cancelar_pedido_cliente(usuario=self.usuario, pedido_id=pedido.pk)  # repetir no repone dos veces
        self.torta.refresh_from_db()
        self.assertEqual(self.torta.stock, 5)
        otro = fabricas.pedido_cliente(self.usuario, [(self.torta.pk, 1)])
        avanzar_pedido(otro.pk, Pedido.Estado.CONFIRMADO)
        with self.assertRaises(ValidationError):
            cancelar_pedido_cliente(usuario=self.usuario, pedido_id=otro.pk)
        with self.assertRaises(PermissionDenied):
            cancelar_pedido_cliente(usuario=self.otro, pedido_id=otro.pk)

    def test_pedidos_ajenos_no_visibles_y_repetir(self):
        pedido = fabricas.pedido_cliente(self.usuario, [(self.torta.pk, 1)])
        self.client.force_login(self.otro)
        self.assertEqual(self.client.get(reverse("tienda:pedido", args=[pedido.pk])).status_code, 404)
        self.client.force_login(self.usuario)
        estado = self.client.get(reverse("tienda:pedido_estado", args=[pedido.pk])).json()
        self.assertEqual(estado["estado"], "pendiente")
        self.assertEqual(estado["firma"], "1|")
        respuesta = self.client.post(reverse("tienda:pedido_repetir", args=[pedido.pk]))
        self.assertRedirects(respuesta, reverse("tienda:checkout"))
        self.assertEqual(self.client.session["carrito"][str(self.torta.pk)]["c"], 1)
        self.assertContains(self.client.get(reverse("tienda:mis_pedidos") + "?ver=activos"), f"N.º {pedido.pk}")


class PaginasTests(TestCase):
    def test_paginas_publicas(self):
        fabricas.producto()
        for nombre in ["nosotros", "tienda", "contacto", "carrito", "personalizadas"]:
            with self.subTest(pagina=nombre):
                self.assertEqual(self.client.get(reverse(f"tienda:{nombre}")).status_code, 200)
        # Una sola página de compra: «Productos» lleva a la tienda conservando la búsqueda.
        self.assertRedirects(self.client.get(reverse("tienda:productos") + "?q=torta"), reverse("tienda:tienda") + "?q=torta")

    def test_contacto_y_bandeja_del_personal(self):
        self.client.post(reverse("tienda:contacto"), {"nombre": " Luis  Díaz ", "correo": "l@x.example", "motivo": "consulta", "asunto": "¿Hacen tortas sin gluten?"})
        mensaje = MensajeContacto.objects.get()
        self.assertEqual(mensaje.nombre, "Luis Díaz")
        self.assertEqual(self.client.get(reverse("tienda:mensajes")).status_code, 302)
        self.client.force_login(fabricas.empleado())
        self.assertContains(self.client.get(reverse("tienda:mensajes")), "sin gluten")
        self.client.post(reverse("tienda:mensajes"), {"mensaje": mensaje.pk})
        mensaje.refresh_from_db()
        self.assertTrue(mensaje.atendido)

    def test_promociones_solo_administrador(self):
        self.client.force_login(fabricas.empleado())
        self.assertEqual(self.client.get(reverse("tienda:promociones")).status_code, 403)
        self.client.force_login(fabricas.administrador())
        self.client.post(
            reverse("tienda:promocion_nueva"),
            {"codigo": "navidad 15", "nombre": "Navidad", "descuento": "15", "fecha_inicio": "2026-12-01", "fecha_fin": "2026-12-31", "activa": "on"},
        )
        self.assertContains(self.client.get(reverse("tienda:promociones")), "NAVIDAD15")
        respuesta = self.client.post(
            reverse("tienda:promocion_nueva"),
            {"codigo": "MAL", "nombre": "Fechas al revés", "descuento": "5", "fecha_inicio": "2026-12-31", "fecha_fin": "2026-12-01"},
        )
        self.assertTrue(respuesta.context["form"].errors)


class DatosPruebaTests(TestCase):
    """El comando de datos ficticios deja la base coherente. Autor: Emerson Flores Calsina."""

    def test_cargar_datos_prueba(self):
        from io import StringIO

        from django.core.management import call_command
        from django.core.management.base import CommandError

        call_command("cargar_datos_prueba", clave=fabricas.CLAVE, clientes=6, pedidos=25, dias=20, semilla=7, stdout=StringIO())
        self.assertEqual(Pedido.objects.count(), 25)
        self.assertFalse(Producto.objects.filter(stock__lt=0).exists())
        for pedido in Pedido.objects.all():
            fechas = list(pedido.historial.values_list("fecha", flat=True))
            self.assertEqual(fechas, sorted(fechas))
            self.assertGreaterEqual(fechas[0], pedido.fecha)
        with self.assertRaises(CommandError):  # no se cargan dos veces
            call_command("cargar_datos_prueba", clave=fabricas.CLAVE, stdout=StringIO())


class LandingTests(TestCase):
    """La página principal es la landing de la tienda. Autor: Emerson Flores Calsina."""

    def test_landing(self):
        torta = fabricas.producto(stock=8)
        fabricas.promocion("BIENVENIDA10")
        respuesta = self.client.get(reverse("inicio"))
        self.assertTemplateUsed(respuesta, "tienda/inicio.html")
        self.assertContains(respuesta, "Grandes momentos")
        self.assertContains(respuesta, torta.nombre)
        self.assertContains(respuesta, "BIENVENIDA10")
        self.assertContains(respuesta, "Yanahuara")  # distritos de la zona de reparto
        self.assertContains(respuesta, reverse("usuarios:registro"))


class DatosListosTests(TestCase):
    """El fixture de demostración se carga sin duplicar registros. Autor: Emerson Flores Calsina."""

    def test_fixture_completo(self):
        import json
        from collections import Counter
        from pathlib import Path

        from django.apps import apps
        from django.contrib.auth import authenticate
        from django.core.management import call_command

        call_command("flush", interactive=False, verbosity=0)
        call_command("loaddata", "datos_mistiniano", verbosity=0)
        ruta = Path(__file__).parent / "fixtures" / "datos_mistiniano.json"
        esperado = Counter(registro["model"] for registro in json.loads(ruta.read_text(encoding="utf8")))
        for modelo, cantidad in esperado.items():
            with self.subTest(modelo=modelo):
                self.assertEqual(apps.get_model(modelo).objects.count(), cantidad)  # las señales no duplican
        for usuario in ("admin", "empleado@mistianos.com", "repartidor"):
            self.assertIsNotNone(authenticate(username=usuario, password="Pasteles-Demo-2026"))



class CaracteristicasTests(TestCase):
    """Tamaños con precio, sabores y dedicatoria. Autor: Emerson Flores Calsina."""

    @classmethod
    def setUpTestData(cls):
        from .models import FichaProducto, Presentacion, Sabor

        cls.torta = fabricas.producto(stock=10, precio="60.00")
        ficha = FichaProducto.objects.create(producto=cls.torta, etiqueta="Nuevo")
        cls.chica = Presentacion.objects.create(ficha=ficha, nombre="20 cm", porciones="12 porciones", precio=Decimal("60"), orden=0)
        cls.grande = Presentacion.objects.create(ficha=ficha, nombre="24 cm", porciones="20 porciones", precio=Decimal("90"), orden=1)
        Sabor.objects.create(ficha=ficha, nombre="Chocolate")
        Sabor.objects.create(ficha=ficha, nombre="Lúcuma")
        cls.usuario = fabricas.cliente()

    def setUp(self):
        self.client.force_login(self.usuario)

    def test_ficha_del_producto(self):
        respuesta = self.client.get(reverse("tienda:producto", args=[self.torta.pk]))
        self.assertContains(respuesta, "24 cm")
        self.assertContains(respuesta, "S/ 90.00")
        self.assertContains(respuesta, "Lúcuma")
        self.assertContains(respuesta, 'id="precios-tamanos"')
        tienda = self.client.get(reverse("tienda:tienda"))
        self.assertContains(tienda, "Desde")
        self.assertContains(tienda, "Elegir tamaño y sabor")

    def test_sin_tamano_lleva_a_la_ficha(self):
        respuesta = self.client.post(reverse("tienda:carrito_agregar"), {"producto": self.torta.pk, "cantidad": 1})
        self.assertRedirects(respuesta, reverse("tienda:producto", args=[self.torta.pk]))
        self.assertNotIn(str(self.torta.pk), self.client.session.get("carrito", {}))

    def test_precio_por_tamano_en_carrito_y_pedido(self):
        self.client.post(reverse("tienda:carrito_agregar"), {
            "producto": self.torta.pk, "cantidad": 2, "presentacion": self.grande.pk,
            "sabor": "Lúcuma", "dedicatoria": "  Feliz   día  ",
        })
        carrito = self.client.get(reverse("tienda:carrito"))
        self.assertContains(carrito, "S/ 180.00")  # 2 × 90
        self.assertContains(carrito, "«Feliz día»")
        # Elegir otro tamaño reemplaza la línea (un producto, una línea).
        self.client.post(reverse("tienda:carrito_agregar"), {"producto": self.torta.pk, "cantidad": 1, "presentacion": self.chica.pk, "sabor": "Chocolate"})
        self.assertEqual(self.client.session["carrito"][str(self.torta.pk)], {"c": 1, "p": self.chica.pk, "s": "Chocolate", "d": ""})
        # Un sabor que no corresponde se rechaza.
        self.client.post(reverse("tienda:carrito_agregar"), {"producto": self.torta.pk, "cantidad": 1, "presentacion": self.grande.pk, "sabor": "Pistacho"})
        self.assertEqual(self.client.session["carrito"][str(self.torta.pk)]["p"], self.chica.pk)
        self.client.post(reverse("tienda:carrito_agregar"), {"producto": self.torta.pk, "cantidad": 1, "presentacion": self.grande.pk, "sabor": "Lúcuma", "dedicatoria": "Ana"})
        self.client.post(reverse("tienda:checkout"), {
            "tipo_entrega": "recojo", "metodo_pago": "efectivo", "token": str(uuid.uuid4()), "accion": "confirmar",
        })
        pedido = Pedido.objects.get()
        detalle = pedido.detalles.get()
        self.assertEqual(detalle.precio_unitario, Decimal("90.00"))  # precio histórico del tamaño
        self.assertEqual(detalle.opcion.resumen, "24 cm · Lúcuma · «Ana»")
        self.assertContains(self.client.get(reverse("tienda:boleta", args=[pedido.pk])), "24 cm · Lúcuma")
        # Repetir el pedido conserva el tamaño y el sabor.
        self.client.post(reverse("tienda:pedido_repetir", args=[pedido.pk]))
        self.assertEqual(self.client.session["carrito"][str(self.torta.pk)]["p"], self.grande.pk)

    def test_gestion_de_opciones(self):
        self.client.force_login(fabricas.empleado())
        url = reverse("tienda:producto_opciones", args=[self.torta.pk])
        self.assertContains(self.client.get(url), "24 cm")
        self.client.force_login(self.usuario)
        self.assertEqual(self.client.get(url).status_code, 403)


class PersonalizadasTests(TestCase):
    """Cotizador y flujo de tortas personalizadas. Autor: Emerson Flores Calsina."""

    def test_estimado_puro(self):
        from .funciones import estimar_personalizada, tabla_precios_json

        self.assertEqual(estimar_personalizada("20cm", "red-velvet", "frutos-rojos", "fondant", ["topper", "flores"]), Decimal("265.00"))
        self.assertEqual(estimar_personalizada("16cm", "vainilla", "manjar", "chantilly"), Decimal("70.00"))
        self.assertEqual(tabla_precios_json()["tamano"]["24cm"], 160.0)

    def test_solicitud_y_cotizacion(self):
        from datetime import timedelta

        from django.utils import timezone

        from .models import SolicitudPersonalizada

        cliente = fabricas.cliente()
        admin = fabricas.administrador()
        self.client.force_login(cliente)
        datos = {
            "nombre": "Ana Pérez", "telefono": "987654321", "correo": "", "ocasion": "cumpleanos",
            "fecha_evento": (timezone.localdate() + timedelta(days=1)).isoformat(),
            "tamano": "24cm", "bizcocho": "chocolate", "relleno": "lucuma", "cobertura": "ganache", "extras": ["topper"],
        }
        respuesta = self.client.post(reverse("tienda:personalizadas"), datos)
        self.assertIn("fecha_evento", respuesta.context["form"].errors)  # anticipación mínima de 3 días
        datos["fecha_evento"] = (timezone.localdate() + timedelta(days=10)).isoformat()
        datos["precio_estimado"] = "1"  # el navegador no puede fijar el precio
        respuesta = self.client.post(reverse("tienda:personalizadas"), datos)
        solicitud = SolicitudPersonalizada.objects.get()
        self.assertEqual(solicitud.precio_estimado, Decimal("220.00"))  # 160 + 0 + 10 + 25 + 25
        self.assertEqual(solicitud.usuario, cliente)
        self.assertContains(self.client.get(respuesta.url), "wa.me/")
        self.assertTrue(Notificacion.objects.filter(usuario=admin, mensaje__contains="personalizada").exists())
        # El personal cotiza y el cliente recibe el aviso.
        self.client.force_login(fabricas.empleado())
        self.client.post(reverse("tienda:solicitud", args=[solicitud.pk]), {"estado": "cotizada", "precio_cotizado": "", "respuesta": ""})
        solicitud.refresh_from_db()
        self.assertEqual(solicitud.estado, "nueva")  # sin precio no se cotiza
        self.client.post(reverse("tienda:solicitud", args=[solicitud.pk]), {"estado": "cotizada", "precio_cotizado": "235.00", "respuesta": "Incluye caja"})
        self.assertTrue(Notificacion.objects.filter(usuario=cliente, mensaje__contains="235.00").exists())
        self.client.force_login(cliente)
        self.assertContains(self.client.get(reverse("tienda:mis_pedidos")), "Aceptar")
        self.client.post(reverse("tienda:solicitud_responder", args=[solicitud.pk]), {"accion": "aceptar"})
        solicitud.refresh_from_db()
        self.assertEqual(solicitud.estado, "aceptada")
