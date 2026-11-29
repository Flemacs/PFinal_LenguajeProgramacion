"""Pruebas de inventario (CU05). Autor: Emerson Flores Calsina."""

import uuid

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from apps.pedidos.servicios import cambiar_estado, registrar_pedido
from apps.pedidos.models import Cliente
from apps.tienda import fabricas
from apps.tienda.models import Notificacion
from .logica import productos_a_reponer
from .models import Inventario, MovimientoInventario, Proveedor
from .servicios import registrar_movimiento

Tipo = MovimientoInventario.Tipo


class LogicaTests(SimpleTestCase):
    def test_reponer_y_agotado(self):
        registros = [
            {"id": 1, "activo": True, "stock": 2, "minimo": 3},
            {"id": 2, "activo": True, "stock": 0, "minimo": 3},
            {"id": 3, "activo": False, "stock": 0, "minimo": 3},
            {"id": 4, "activo": True, "stock": 9, "minimo": 3},
        ]
        self.assertEqual(productos_a_reponer(registros), ({1, 2}, {2}))
        self.assertEqual(productos_a_reponer([]), (set(), set()))


class MovimientosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = fabricas.administrador()
        cls.empleado = fabricas.empleado()
        cls.producto = fabricas.producto(stock=10)

    def test_alta_de_producto_registra_stock_inicial(self):
        movimiento = MovimientoInventario.objects.get(producto=self.producto)
        self.assertEqual((movimiento.tipo, movimiento.cantidad, movimiento.stock_resultante), (Tipo.INICIAL, 10, 10))

    def test_entrada_salida_y_ajuste(self):
        registrar_movimiento(usuario=self.empleado, producto_id=self.producto.pk, tipo="entrada", cantidad=5)
        registrar_movimiento(usuario=self.empleado, producto_id=self.producto.pk, tipo="salida", cantidad=3, motivo="Merma")
        ajuste = registrar_movimiento(usuario=self.empleado, producto_id=self.producto.pk, tipo="ajuste", cantidad=11)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 11)
        self.assertEqual((ajuste.cantidad, ajuste.stock_resultante), (-1, 11))
        with self.assertRaises(ValidationError):
            registrar_movimiento(usuario=self.empleado, producto_id=self.producto.pk, tipo="salida", cantidad=50)
        with self.assertRaises(ValidationError):
            registrar_movimiento(usuario=self.empleado, producto_id=999999, tipo="entrada", cantidad=1)
        with self.assertRaises(PermissionDenied):
            registrar_movimiento(usuario=fabricas.cliente(), producto_id=self.producto.pk, tipo="entrada", cantidad=1)

    def test_alerta_de_stock_bajo_una_sola_vez(self):
        registrar_movimiento(usuario=self.empleado, producto_id=self.producto.pk, tipo="salida", cantidad=8)
        registrar_movimiento(usuario=self.empleado, producto_id=self.producto.pk, tipo="salida", cantidad=0 + 1)
        alertas = Notificacion.objects.filter(usuario=self.admin, mensaje__startswith="Reponer")
        self.assertEqual(alertas.count(), 2)  # «stock bajo (2)» y «stock bajo (1)» son mensajes distintos
        registrar_movimiento(usuario=self.empleado, producto_id=self.producto.pk, tipo="entrada", cantidad=1)
        registrar_movimiento(usuario=self.empleado, producto_id=self.producto.pk, tipo="salida", cantidad=1)
        self.assertEqual(alertas.count(), 2)  # mismo mensaje sin leer: no se repite
        self.assertFalse(Notificacion.objects.filter(usuario=self.empleado).exists())

    def test_ventas_cancelaciones_y_ediciones_quedan_registradas(self):
        cliente = Cliente.objects.create(nombres="A", apellidos="B", telefono="999999")
        pedido = registrar_pedido(
            usuario=self.empleado, cliente_id=cliente.pk, lineas=[(self.producto.pk, 4)], token=uuid.uuid4()
        )
        venta = MovimientoInventario.objects.get(tipo=Tipo.VENTA)
        self.assertEqual((venta.cantidad, venta.stock_resultante, venta.pedido), (-4, 6, pedido))
        cambiar_estado(usuario=self.empleado, pedido_id=pedido.pk, nuevo_estado="cancelado")
        devolucion = MovimientoInventario.objects.get(tipo=Tipo.DEVOLUCION)
        self.assertEqual((devolucion.cantidad, devolucion.stock_resultante), (4, 10))
        self.client.force_login(self.empleado)
        datos = {"codigo": "P-1", "nombre": "Torta", "categoria": self.producto.categoria_id, "precio": "50.00", "stock": "7", "activo": "on"}
        self.client.post(reverse("editar", args=[self.producto.pk]), datos)
        edicion = MovimientoInventario.objects.filter(tipo=Tipo.AJUSTE).get()
        self.assertEqual((edicion.cantidad, edicion.stock_resultante), (-3, 7))


class PaginasInventarioTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.empleado = fabricas.empleado()
        cls.bajo = fabricas.producto("B-1", "Brownie", "8.00", 1)
        cls.alto = fabricas.producto("A-1", "Alfajor", "4.00", 30)

    def setUp(self):
        self.client.force_login(self.empleado)

    def test_listado_y_filtro_por_reponer(self):
        respuesta = self.client.get(reverse("inventario:inventario") + "?bajo=1")
        self.assertContains(respuesta, "Brownie")
        self.assertNotContains(respuesta, "Alfajor")
        self.assertEqual(respuesta.context["resumen"]["bajo_minimo"], 1)

    def test_formularios(self):
        self.client.post(reverse("inventario:proveedor_nuevo"), {"nombre": "Harinas SAC", "ruc": "20123456789"})
        proveedor = Proveedor.objects.get()
        self.client.post(reverse("inventario:editar", args=[self.alto.pk]), {"proveedor": proveedor.pk, "stock_minimo": 40})
        self.assertEqual(Inventario.objects.get(producto=self.alto).stock_minimo, 40)
        self.client.post(reverse("inventario:movimiento_nuevo"), {"producto": self.bajo.pk, "tipo": "entrada", "cantidad": 9})
        self.bajo.refresh_from_db()
        self.assertEqual(self.bajo.stock, 10)
        self.assertContains(self.client.get(reverse("inventario:movimientos") + f"?producto={self.bajo.pk}"), "+9")

    def test_cliente_sin_acceso(self):
        self.client.force_login(fabricas.cliente())
        self.assertEqual(self.client.get(reverse("inventario:inventario")).status_code, 403)
