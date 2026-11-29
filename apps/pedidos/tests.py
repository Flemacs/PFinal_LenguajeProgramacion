"""Pruebas de pedidos e inferencia. Autor: Kevin Santiago Morales Zúñiga. Colaborador: Juan Velasquez."""

import uuid
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from decimal import Decimal
from threading import Barrier
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connections, close_old_connections, IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import Client, SimpleTestCase, TestCase, TransactionTestCase
from django.urls import reverse
from apps.catalogo.models import Categoria, Producto
from .logica import inferir_disponibilidad
from .models import Cliente, Pedido, DetallePedido
from .servicios import registrar_pedido, cambiar_estado


class LogicaTests(SimpleTestCase):
    def test_reglas_cantidad_y_ausencia_de_efectos(self):
        hechos = [
            {"id": 1, "activo": True, "stock": 3},
            {"id": 2, "activo": False, "stock": 8},
            {"id": 3, "activo": True, "stock": 0},
        ]
        original = deepcopy(hechos)
        self.assertEqual(
            inferir_disponibilidad(hechos, 2), {"disponibles": [1], "cubren": [1]}
        )
        self.assertEqual(inferir_disponibilidad(hechos, 4)["cubren"], [])
        self.assertEqual(inferir_disponibilidad([]), {"disponibles": [], "cubren": []})
        self.assertEqual(hechos, original)

    def test_cantidad_invalida(self):
        for cantidad in [0, -1, True, "1", 2147483648]:
            with self.subTest(cantidad=cantidad), self.assertRaises(ValueError):
                inferir_disponibilidad([], cantidad)

    def test_consultas_en_hilos_aislados(self):
        def consulta(i):
            return inferir_disponibilidad([{"id": i, "stock": 1, "activo": True}])[
                "cubren"
            ]

        with ThreadPoolExecutor(max_workers=2) as executor:
            self.assertEqual(list(executor.map(consulta, [11, 22])), [[11], [22]])


class PedidoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(
            "pedidos_prueba", is_staff=True
        )
        cls.normal = get_user_model().objects.create_user("sin_permiso")
        cls.categoria = Categoria.objects.create(nombre="Tortas")
        cls.producto = Producto.objects.create(
            codigo="TEST-1",
            nombre="Producto",
            stock=5,
            precio=Decimal("12.35"),
            categoria=cls.categoria,
        )
        cls.otro = Producto.objects.create(
            codigo="TEST-2",
            nombre="Otro",
            stock=0,
            precio=Decimal("5.00"),
            categoria=cls.categoria,
        )
        cls.cliente = Cliente.objects.create(
            nombres="Cliente", apellidos="Ficticio", telefono="000000000"
        )

    def registrar(self, **cambios):
        return registrar_pedido(
            **(
                dict(
                    usuario=self.usuario,
                    cliente_id=self.cliente.pk,
                    lineas=[(self.producto.pk, 2)],
                    token=uuid.uuid4(),
                )
                | cambios
            )
        )

    def test_registro_reserva_precio_historico_y_total_exacto(self):
        pedido = self.registrar()
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 3)
        self.assertEqual(pedido.total, Decimal("24.70"))
        self.producto.precio = Decimal("99.99")
        self.producto.save()
        pedido.refresh_from_db()
        self.assertEqual(pedido.total, Decimal("24.70"))

    def test_invalido_no_crea_ni_descuenta(self):
        variantes = [
            [(self.producto.pk, 6)],
            [(self.producto.pk, 1), (self.otro.pk, 1)],
            [(self.producto.pk, -1)],
            [(self.producto.pk, 1), (self.producto.pk, 1)],
            [],
        ]
        for lineas in variantes:
            with self.subTest(lineas=lineas), self.assertRaises(ValidationError):
                self.registrar(lineas=lineas)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 5)
        self.assertEqual(Pedido.objects.count(), 0)

    def test_producto_inactivo_rechazado(self):
        Producto.objects.filter(pk=self.producto.pk).update(activo=False)
        with self.assertRaises(ValidationError):
            self.registrar()

    def test_doble_envio_solo_reserva_una_vez(self):
        token = uuid.uuid4()
        pedido = self.registrar(token=token)
        repetido = self.registrar(token=token)
        self.assertEqual(pedido.pk, repetido.pk)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 3)
        with self.assertRaises(ValidationError):
            self.registrar(token=token, observaciones="Otro contenido")

    def test_cancelacion_repetida_y_estado_final(self):
        pedido = self.registrar()
        for _ in range(2):
            cambiar_estado(
                usuario=self.usuario, pedido_id=pedido.pk, nuevo_estado="cancelado"
            )
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 5)
        with self.assertRaises(ValidationError):
            cambiar_estado(
                usuario=self.usuario, pedido_id=pedido.pk, nuevo_estado="confirmado"
            )

    def test_flujo_entregado_no_restituye_stock(self):
        pedido = self.registrar()
        for estado in ["confirmado", "en_preparacion", "entregado"]:
            cambiar_estado(
                usuario=self.usuario, pedido_id=pedido.pk, nuevo_estado=estado
            )
        with self.assertRaises(ValidationError):
            cambiar_estado(
                usuario=self.usuario, pedido_id=pedido.pk, nuevo_estado="cancelado"
            )
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 3)

    def test_referencias_protegidas_y_usuario_anulable(self):
        pedido = self.registrar()
        with self.assertRaises(ProtectedError):
            self.cliente.delete()
        with self.assertRaises(ProtectedError):
            self.producto.delete()
        self.usuario.delete()
        pedido.refresh_from_db()
        self.assertIsNone(pedido.creado_por)

    def test_restricciones_sql(self):
        pedido = self.registrar()
        for cambio in [dict(cantidad=0), dict(precio_unitario=0)]:
            with self.subTest(cambio=cambio), self.assertRaises(
                IntegrityError
            ), transaction.atomic():
                DetallePedido.objects.filter(pedido=pedido).update(**cambio)

    def test_permisos_de_vistas_y_servicios(self):
        with self.assertRaises(PermissionDenied):
            self.registrar(usuario=self.normal)
        rutas = [
            reverse(n)
            for n in [
                "clientes",
                "cliente_nuevo",
                "pedidos",
                "pedido_nuevo",
                "consulta_logica",
            ]
        ]
        for ruta in rutas:
            self.assertEqual(self.client.get(ruta).status_code, 302)
        self.client.force_login(self.normal)
        for ruta in rutas:
            self.assertEqual(self.client.get(ruta).status_code, 403)
            self.assertEqual(self.client.post(ruta).status_code, 403)

    def test_crud_cliente_y_proteccion_por_pedido(self):
        self.client.force_login(self.usuario)
        datos = dict(
            nombres="Demo",
            apellidos="Cliente",
            telefono="000000000",
            correo="",
            direccion="",
        )
        invalido = self.client.post(reverse("cliente_nuevo"), datos | {"telefono": "------"})
        self.assertTrue(invalido.context["form"].has_error("telefono"))
        self.assertFalse(Cliente.objects.filter(nombres="Demo").exists())
        self.assertRedirects(
            self.client.post(reverse("cliente_nuevo"), datos), reverse("clientes")
        )
        cliente = Cliente.objects.get(nombres="Demo")
        datos["nombres"] = "Editado"
        self.client.post(reverse("cliente_editar", args=[cliente.pk]), datos)
        cliente.refresh_from_db()
        self.assertEqual(cliente.nombres, "Editado")
        self.client.get(reverse("cliente_eliminar", args=[cliente.pk]))
        self.assertTrue(Cliente.objects.filter(pk=cliente.pk).exists())
        self.client.post(reverse("cliente_eliminar", args=[cliente.pk]))
        self.assertFalse(Cliente.objects.filter(pk=cliente.pk).exists())
        self.registrar()
        self.client.post(reverse("cliente_eliminar", args=[self.cliente.pk]))
        self.assertTrue(Cliente.objects.filter(pk=self.cliente.pk).exists())

    def test_formulario_pedido_y_csrf(self):
        self.client.force_login(self.usuario)
        datos = {
            "cliente": self.cliente.pk,
            "token": str(uuid.uuid4()),
            "observaciones": "",
            "lineas-TOTAL_FORMS": "1",
            "lineas-INITIAL_FORMS": "0",
            "lineas-0-producto": self.producto.pk,
            "lineas-0-cantidad": "2",
        }
        respuesta = self.client.post(reverse("pedido_nuevo"), datos)
        self.assertEqual(respuesta.status_code, 302)
        pedido = Pedido.objects.get()
        self.assertContains(
            self.client.get(reverse("pedido_detalle", args=[pedido.pk])), "24.70"
        )
        seguro = Client(enforce_csrf_checks=True)
        seguro.force_login(self.usuario)
        for ruta in [
            reverse("pedido_nuevo"),
            reverse("cliente_nuevo"),
            reverse("pedido_detalle", args=[pedido.pk]),
            reverse("cliente_eliminar", args=[self.cliente.pk]),
        ]:
            self.assertEqual(seguro.post(ruta, datos).status_code, 403)
        self.assertContains(self.client.get(reverse("consulta_logica")), "pyDatalog")
        self.assertEqual(
            self.client.get(reverse("pedido_detalle", args=[99999])).status_code, 404
        )


class ConcurrenciaTests(TransactionTestCase):
    def setUp(self):
        self.usuario = get_user_model().objects.create_user(
            "concurrencia", is_staff=True
        )
        categoria = Categoria.objects.create(nombre="Prueba")
        self.producto = Producto.objects.create(
            codigo="CON-1",
            nombre="Concurrente",
            precio=Decimal("1.00"),
            stock=5,
            categoria=categoria,
        )
        self.clientes = [
            Cliente.objects.create(
                nombres=f"Demo {i}", apellidos="Ficticio", telefono="000000000"
            )
            for i in range(2)
        ]

    def test_dos_pedidos_no_venden_las_mismas_unidades(self):
        barrera = Barrier(2)

        def comprar(cliente):
            close_old_connections()
            try:
                barrera.wait(timeout=10)
                registrar_pedido(
                    usuario=self.usuario,
                    cliente_id=cliente.pk,
                    lineas=[(self.producto.pk, 4)],
                    token=uuid.uuid4(),
                )
                return "registrado"
            except ValidationError:
                return "sin_stock"
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            resultados = list(executor.map(comprar, self.clientes))
        self.assertCountEqual(resultados, ["registrado", "sin_stock"])
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 1)
        self.assertEqual(Pedido.objects.count(), 1)

    def test_cancelaciones_simultaneas_reponen_una_vez(self):
        pedido = registrar_pedido(
            usuario=self.usuario,
            cliente_id=self.clientes[0].pk,
            lineas=[(self.producto.pk, 2)],
            token=uuid.uuid4(),
        )
        barrera = Barrier(2)

        def cancelar(_):
            close_old_connections()
            try:
                barrera.wait(timeout=10)
                cambiar_estado(
                    usuario=self.usuario, pedido_id=pedido.pk, nuevo_estado="cancelado"
                )
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            list(executor.map(cancelar, range(2)))
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 5)


class PanelYExportacionTests(TestCase):
    """Panel de reportes, exportación CSV y búsquedas con caracteres NUL."""

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.usuario = User.objects.create_user("panel_prueba", password="x", is_staff=True)
        cat = Categoria.objects.create(nombre="Tortas")
        cls.a = Producto.objects.create(codigo="P-A", nombre="A", stock=10, precio=Decimal("10.00"), categoria=cat)
        cls.b = Producto.objects.create(codigo="P-B", nombre="B", stock=2, precio=Decimal("3.50"), categoria=cat)
        cls.cliente = Cliente.objects.create(nombres="=Ana", apellidos="Prueba", telefono="123456")

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.usuario)

    def pedido(self, lineas, **kw):
        return registrar_pedido(
            usuario=self.usuario, cliente_id=self.cliente.pk, lineas=lineas,
            token=uuid.uuid4(), **kw,
        )

    def test_panel_excluye_cancelados_y_ordena_ranking(self):
        self.pedido([(self.a.pk, 3), (self.b.pk, 1)])  # 33.50
        cancelado = self.pedido([(self.a.pk, 5)])
        cambiar_estado(usuario=self.usuario, pedido_id=cancelado.pk, nuevo_estado="cancelado")
        r = self.client.get(reverse("panel"))
        datos = r.context["datos"]
        self.assertEqual(datos["total_pedidos"], 2)
        self.assertEqual(datos["ingresos"], Decimal("33.50"))
        self.assertEqual(datos["promedio"], Decimal("33.50"))
        self.assertEqual(datos["top_productos"][0]["producto__codigo"], "P-A")
        self.assertEqual(datos["top_productos"][0]["unidades"], 3)
        self.assertEqual([p.codigo for p in datos["stock_bajo"]], ["P-B"])

    def test_panel_parametros_invalidos_no_fallan(self):
        for q in ["?periodo=abc&umbral=-5", "?umbral=99999999999", "?umbral=%00", "?periodo=30"]:
            with self.subTest(q=q):
                self.assertEqual(self.client.get(reverse("panel") + q).status_code, 200)

    def test_panel_vacio(self):
        datos = self.client.get(reverse("panel")).context["datos"]
        self.assertEqual(datos["ingresos"], Decimal("0.00"))
        self.assertEqual(datos["promedio"], Decimal("0.00"))

    def test_exportar_csv_filtra_y_neutraliza_formulas(self):
        self.pedido([(self.a.pk, 1)], observaciones="@cmd")
        otro = self.pedido([(self.b.pk, 1)])
        cambiar_estado(usuario=self.usuario, pedido_id=otro.pk, nuevo_estado="cancelado")
        r = self.client.get(reverse("pedidos_exportar"), {"estado": "pendiente"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("text/csv", r["Content-Type"])
        texto = r.content.decode("utf-8-sig")
        self.assertIn("P-A x1", texto)
        self.assertNotIn("P-B", texto)
        self.assertIn("'=Ana Prueba", texto)
        self.assertIn("'@cmd", texto)
        self.assertIn("10.00", texto)

    def test_exportar_y_panel_requieren_personal(self):
        anonimo = Client()
        for nombre in ["panel", "pedidos_exportar"]:
            self.assertEqual(anonimo.get(reverse(nombre)).status_code, 302)
        normal = Client()
        normal.force_login(get_user_model().objects.create_user("no_staff"))
        for nombre in ["panel", "pedidos_exportar"]:
            self.assertEqual(normal.get(reverse(nombre)).status_code, 403)

    def test_busquedas_con_nul_no_provocan_error_500(self):
        for url in ["/catalogo/?q=%00", "/catalogo/?q=a%00b&categoria=%00",
                    "/gestion/productos/?q=%00", "/gestion/clientes/?q=%00"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_disponibilidad_con_otros_parametros_usa_cantidad_por_defecto(self):
        r = self.client.get(reverse("consulta_logica") + "?x=1")
        self.assertTrue(r.context["form"].is_valid())
