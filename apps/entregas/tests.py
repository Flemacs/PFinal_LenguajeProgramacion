"""Pruebas de entregas (CU08). Autor: Emerson Flores Calsina."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from apps.pedidos.models import Pedido
from apps.pedidos.servicios import cambiar_estado
from apps.tienda import fabricas
from apps.tienda.models import Notificacion
from apps.tienda.servicios import avanzar_pedido
from .logica import repartidores_libres
from .models import Entrega
from .servicios import (
    asignar_entrega,
    confirmar_entrega,
    iniciar_ruta,
    pedidos_por_asignar,
    repartidores_disponibles,
    reportar_incidencia,
)


class LogicaTests(SimpleTestCase):
    def test_libres(self):
        self.assertEqual(repartidores_libres([1, 2, 3], [(1, True), (2, False)]), [2, 3])
        self.assertEqual(repartidores_libres([], []), [])


class FlujoEntregaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = fabricas.administrador()
        cls.rep = fabricas.repartidor()
        cls.otro_rep = fabricas.repartidor("repartidor2")
        cls.cliente = fabricas.cliente()
        cls.producto = fabricas.producto(stock=20)

    def pedido_confirmado(self, tipo="delivery"):
        pedido = fabricas.pedido_cliente(self.cliente, [(self.producto.pk, 1)], tipo_entrega=tipo)
        avanzar_pedido(pedido.pk, Pedido.Estado.CONFIRMADO)
        return pedido

    def test_flujo_completo(self):
        pedido = self.pedido_confirmado()
        self.assertIn(pedido, pedidos_por_asignar())
        entrega = asignar_entrega(usuario=self.admin, pedido_id=pedido.pk, repartidor=self.rep, placa="v1a-234", tiempo_estimado=30)
        pedido.refresh_from_db()
        self.assertEqual(pedido.estado, Pedido.Estado.EN_PREPARACION)
        self.assertEqual(entrega.placa_vehiculo, "V1A-234")
        self.assertNotIn(self.rep, repartidores_disponibles())  # ocupado según Datalog
        self.assertTrue(Notificacion.objects.filter(usuario=self.rep, pedido=pedido).exists())
        with self.assertRaises(ValidationError):
            confirmar_entrega(usuario=self.rep, entrega_id=entrega.pk)  # primero debe salir
        with self.assertRaises(PermissionDenied):
            iniciar_ruta(usuario=self.otro_rep, entrega_id=entrega.pk)
        iniciar_ruta(usuario=self.rep, entrega_id=entrega.pk)
        self.assertTrue(Notificacion.objects.filter(usuario=self.cliente, mensaje__contains="en camino").exists())
        confirmar_entrega(usuario=self.rep, entrega_id=entrega.pk)
        pedido.refresh_from_db()
        entrega.refresh_from_db()
        self.assertEqual(pedido.estado, Pedido.Estado.ENTREGADO)
        self.assertIsNotNone(entrega.duracion_minutos)
        self.assertIn(self.rep, repartidores_disponibles())
        self.assertEqual(
            list(pedido.historial.values_list("estado_actual", flat=True)),
            ["pendiente", "confirmado", "en_preparacion", "entregado"],
        )

    def test_incidencia_y_reprogramacion(self):
        pedido = self.pedido_confirmado()
        entrega = asignar_entrega(usuario=self.admin, pedido_id=pedido.pk, repartidor=self.rep)
        with self.assertRaises(ValidationError):
            reportar_incidencia(usuario=self.rep, entrega_id=entrega.pk, motivo="   ")
        reportar_incidencia(usuario=self.rep, entrega_id=entrega.pk, motivo="Cliente ausente")
        self.assertTrue(Notificacion.objects.filter(usuario=self.admin, mensaje__contains="Cliente ausente").exists())
        self.assertIn(pedido, pedidos_por_asignar())
        entrega = asignar_entrega(usuario=self.admin, pedido_id=pedido.pk, repartidor=self.otro_rep)
        self.assertEqual((entrega.intentos, entrega.estado), (2, Entrega.Estado.ASIGNADA))

    def test_restricciones_de_asignacion(self):
        pendiente = fabricas.pedido_cliente(self.cliente, [(self.producto.pk, 1)])
        with self.assertRaises(ValidationError):
            asignar_entrega(usuario=self.admin, pedido_id=pendiente.pk, repartidor=self.rep)
        recojo = self.pedido_confirmado("recojo")
        self.assertNotIn(recojo, pedidos_por_asignar())
        with self.assertRaises(ValidationError):
            asignar_entrega(usuario=self.admin, pedido_id=recojo.pk, repartidor=self.rep)
        pedido = self.pedido_confirmado()
        asignar_entrega(usuario=self.admin, pedido_id=pedido.pk, repartidor=self.rep)
        otro = self.pedido_confirmado()
        with self.assertRaises(ValidationError):  # el repartidor ya está ocupado
            asignar_entrega(usuario=self.admin, pedido_id=otro.pk, repartidor=self.rep)
        with self.assertRaises(PermissionDenied):
            asignar_entrega(usuario=fabricas.empleado(), pedido_id=otro.pk, repartidor=self.otro_rep)

    def test_cancelar_pedido_libera_al_repartidor(self):
        pedido = self.pedido_confirmado()
        entrega = asignar_entrega(usuario=self.admin, pedido_id=pedido.pk, repartidor=self.rep)
        cambiar_estado(usuario=self.admin, pedido_id=pedido.pk, nuevo_estado="cancelado")
        entrega.refresh_from_db()
        self.assertEqual(entrega.estado, Entrega.Estado.CANCELADA)
        self.assertIn(self.rep, repartidores_disponibles())

    def test_paginas(self):
        pedido = self.pedido_confirmado()
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("entregas:panel")), f"N.º {pedido.pk}")
        respuesta = self.client.post(
            reverse("entregas:asignar", args=[pedido.pk]), {"repartidor": self.rep.pk, "placa": "", "tiempo_estimado": 45}
        )
        self.assertRedirects(respuesta, reverse("entregas:panel"))
        self.client.force_login(self.rep)
        self.assertContains(self.client.get(reverse("entregas:mis_entregas")), "Salir a entregar")
        entrega = Entrega.objects.get()
        self.client.post(reverse("entregas:accion", args=[entrega.pk, "salir"]))
        self.client.post(reverse("entregas:accion", args=[entrega.pk, "entregar"]))
        entrega.refresh_from_db()
        self.assertEqual(entrega.estado, Entrega.Estado.ENTREGADA)
        self.assertEqual(self.client.get(reverse("entregas:panel")).status_code, 403)
