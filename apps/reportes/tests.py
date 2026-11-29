"""Pruebas de reportes (CU06). Autor: Emerson Flores Calsina."""

import json
from datetime import date
from decimal import Decimal

from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.tienda import fabricas
from . import analisis
from .models import Reporte, TipoReporte


class AnalisisTests(SimpleTestCase):
    def test_ventas_diarias(self):
        d1, d2 = date(2026, 11, 1), date(2026, 11, 2)
        registros = [
            {"pedido_id": 1, "fecha": d1, "estado": "entregado", "importe": Decimal("50"), "descuento": Decimal("5")},
            {"pedido_id": 1, "fecha": d1, "estado": "entregado", "importe": Decimal("20"), "descuento": Decimal("5")},
            {"pedido_id": 2, "fecha": d2, "estado": "pendiente", "importe": Decimal("30"), "descuento": Decimal("0")},
            {"pedido_id": 3, "fecha": d2, "estado": "cancelado", "importe": Decimal("99"), "descuento": Decimal("0")},
        ]
        resultado = analisis.ventas_diarias(registros)
        self.assertEqual(resultado.filas, [["01/11/2026", 1, 70.0, 5.0, 65.0], ["02/11/2026", 1, 30.0, 0.0, 30.0]])
        self.assertEqual(resultado.resumen["Ingresos totales (S/)"], 95.0)
        self.assertEqual(resultado.resumen["Promedio diario (S/)"], 47.5)
        self.assertEqual(resultado.grafico[0][2], 100.0)
        self.assertEqual(analisis.ventas_diarias([]), analisis.VACIO)

    def test_ventas_por_producto(self):
        registros = [
            {"codigo": "A", "nombre": "Torta", "categoria": "Tortas", "cantidad": 3, "importe": Decimal("150"), "estado": "entregado"},
            {"codigo": "B", "nombre": "Alfajor", "categoria": "Bocaditos", "cantidad": 10, "importe": Decimal("50"), "estado": "pendiente"},
        ]
        resultado = analisis.ventas_por_producto(registros)
        self.assertEqual(resultado.filas[0][1], "Alfajor")  # ordenado por unidades
        self.assertAlmostEqual(sum(f[5] for f in resultado.filas), 100.0)
        self.assertEqual(resultado.resumen["Categoría líder"], "Tortas (75.0 %)")

    def test_inventario_usuarios_y_entregas(self):
        inventario = analisis.inventario_valorizado([
            {"codigo": "A", "producto": "Torta", "categoria": "T", "stock": 0, "minimo": 3, "precio": Decimal("10"), "activo": True},
            {"codigo": "B", "producto": "Pie", "categoria": "T", "stock": 2, "minimo": 3, "precio": Decimal("5"), "activo": True},
            {"codigo": "C", "producto": "Kek", "categoria": "P", "stock": 9, "minimo": 3, "precio": Decimal("2"), "activo": False},
        ])
        self.assertEqual(inventario.resumen["Por reponer"], 2)
        self.assertEqual(inventario.resumen["Valor total (S/)"], 28.0)
        self.assertEqual(sorted(f[7] for f in inventario.filas), ["Agotado", "Inactivo", "Reponer"])
        usuarios = analisis.usuarios_por_rol([{"rol": "Cliente", "activo": True}, {"rol": "Cliente", "activo": False}])
        self.assertEqual(usuarios.filas, [["Cliente", 1, 1, 2]])
        entregas = analisis.desempeno_entregas([
            {"repartidor": "Raúl", "estado": "entregada", "duracion": 30, "estimado": 45},
            {"repartidor": "Raúl", "estado": "entregada", "duracion": 60, "estimado": 45},
            {"repartidor": "Raúl", "estado": "fallida", "duracion": None, "estimado": 45},
        ])
        self.assertEqual(entregas.filas, [["Raúl", 3, 2, 1, 45.0, 50.0]])


class VistasReportesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = fabricas.administrador()
        cls.cliente = fabricas.cliente()
        cls.producto = fabricas.producto(stock=10)

    def setUp(self):
        self.client.force_login(self.admin)

    def test_tipos_y_permisos(self):
        self.assertEqual(TipoReporte.objects.count(), 5)
        self.assertContains(self.client.get(reverse("reportes:inicio")), "Ventas por día")
        self.client.force_login(fabricas.empleado())
        self.assertEqual(self.client.get(reverse("reportes:inicio")).status_code, 403)

    def test_generar_guardar_y_exportar(self):
        fabricas.pedido_cliente(self.cliente, [(self.producto.pk, 2)])
        hoy = timezone.localdate().isoformat()
        url = reverse("reportes:generar", args=["ventas-producto"])
        respuesta = self.client.get(url, {"generar": 1, "inicio": hoy, "fin": hoy})
        self.assertContains(respuesta, "Torta de prueba")
        self.assertEqual(Reporte.objects.get().filas, 1)
        csv = self.client.get(url, {"generar": 1, "inicio": hoy, "fin": hoy, "formato": "csv"})
        self.assertTrue(csv.content.decode().startswith("﻿Código,Producto"))
        datos = json.loads(self.client.get(url, {"generar": 1, "inicio": hoy, "fin": hoy, "formato": "json"}).content)
        self.assertEqual(datos["filas"][0]["Unidades"], 2)
        self.assertEqual(Reporte.objects.count(), 1)  # las descargas no duplican el registro

    def test_parametros_faltantes_y_sin_datos(self):
        url = reverse("reportes:generar", args=["ventas-diarias"])
        respuesta = self.client.get(url, {"generar": 1, "inicio": "2026-05-10", "fin": "2026-05-01"})
        self.assertIn("fin", respuesta.context["form"].errors)
        self.assertEqual(Reporte.objects.count(), 0)
        respuesta = self.client.get(url, {"generar": 1, "inicio": "2020-01-01", "fin": "2020-01-31"})
        self.assertContains(respuesta, "No hay información disponible")
        inventario = self.client.get(reverse("reportes:generar", args=["inventario"]), {"generar": 1})
        self.assertContains(inventario, "Valor total")
