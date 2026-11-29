"""Pruebas con PostgreSQL. Autor: Kevin Santiago Morales Zúñiga."""

from copy import deepcopy
from decimal import Decimal
from io import StringIO
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import Client, TestCase, SimpleTestCase
from django.urls import reverse
from .forms import ProductoForm
from .funciones import valor_stock
from .models import Categoria, Producto
from .analisis import resumir_catalogo, tabla_catalogo


class FuncionTests(SimpleTestCase):
    def test_analisis_numpy_pandas_sin_mutar_entrada(self):
        datos = [
            {"codigo": "A", "categoria": "Tortas", "stock": 2, "activo": True},
            {"codigo": "B", "categoria": "Tortas", "stock": 0, "activo": False},
            {"codigo": "C", "categoria": "Postres", "stock": 3, "activo": True},
        ]
        copia = deepcopy(datos)
        resumen = resumir_catalogo(datos)
        self.assertEqual(resumen["unidades"], 5)
        self.assertEqual(resumen["sin_stock"], 1)
        self.assertEqual(resumen["activos"], 2)
        self.assertEqual(
            resumen["por_categoria"][1],
            {"categoria": "Tortas", "productos": 2, "unidades": 2, "sin_stock": 1},
        )
        self.assertEqual(datos, copia)
        self.assertEqual(resumir_catalogo([])["unidades"], 0)
        self.assertEqual(resumir_catalogo([])["por_categoria"], [])
        self.assertIn("sin_stock", tabla_catalogo(datos).to_csv(index=False))

    def test_importe_exacto_sin_mutacion(self):
        datos = [(Decimal("0.10"), 3), (Decimal("2.35"), 2)]
        original = deepcopy(datos)
        self.assertEqual(valor_stock(datos), Decimal("5.00"))
        self.assertEqual(datos, original)
        self.assertEqual(valor_stock([]), Decimal("0.00"))


class CatalogoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cat = Categoria.objects.create(nombre="Tortas")
        cls.otra = Categoria.objects.create(nombre="Postres")
        cls.producto = Producto.objects.create(
            codigo="abc-1",
            nombre="Torta de prueba",
            precio=Decimal("12.50"),
            stock=2,
            categoria=cls.cat,
        )
        cls.oculto = Producto.objects.create(
            codigo="OCULTO",
            nombre="Producto inactivo",
            precio=Decimal("4.00"),
            stock=0,
            categoria=cls.otra,
            activo=False,
        )
        cls.staff = get_user_model().objects.create_user(
            "personal", password="ClaveSoloDePrueba!92", is_staff=True
        )
        cls.normal = get_user_model().objects.create_user(
            "visitante", password="ClaveSoloDePrueba!92"
        )

    def datos(self, **cambios):
        datos = dict(
            codigo="NUEVO",
            nombre="Producto nuevo",
            categoria=self.cat.pk,
            descripcion="Prueba",
            precio="10.20",
            stock=3,
            activo=True,
        )
        return datos | cambios

    def test_crud_persistente(self):
        self.client.force_login(self.staff)
        self.assertRedirects(
            self.client.post(reverse("nuevo"), self.datos()), reverse("gestion")
        )
        p = Producto.objects.get(codigo="NUEVO")
        self.assertContains(
            self.client.get(reverse("detalle", args=[p.pk])), "Producto nuevo"
        )
        self.client.post(reverse("editar", args=[p.pk]), self.datos(nombre="Editado"))
        p.refresh_from_db()
        self.assertEqual(p.nombre, "Editado")
        self.client.post(reverse("eliminar", args=[p.pk]))
        self.assertFalse(Producto.objects.filter(pk=p.pk).exists())

    def test_formularios_invalidos_no_persisten(self):
        self.client.force_login(self.staff)
        for cambio in [
            dict(precio="0"),
            dict(precio="-1"),
            dict(stock=-1),
            dict(codigo="abc-1"),
            dict(codigo="NO VALIDO"),
            dict(precio="1.234"),
        ]:
            with self.subTest(cambio=cambio):
                response = self.client.post(reverse("nuevo"), self.datos(**cambio))
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context["form"].errors)
                self.assertEqual(Producto.objects.count(), 2)

    def test_normalizacion_y_validacion_modelo(self):
        self.assertEqual(self.producto.codigo, "ABC-1")
        self.producto.stock = -1
        with self.assertRaises(ValidationError):
            self.producto.save()
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 2)

    def test_restricciones_postgresql(self):
        for cambio in [
            dict(precio=0),
            dict(stock=-1),
            dict(codigo="OCULTO"),
            dict(codigo="minuscula"),
        ]:
            with self.subTest(cambio=cambio), self.assertRaises(
                IntegrityError
            ), transaction.atomic():
                Producto.objects.filter(pk=self.producto.pk).update(**cambio)

    def test_categoria_protegida(self):
        with self.assertRaises(ProtectedError):
            self.cat.delete()

    def test_catalogo_excluye_inactivos_y_muestra_sin_stock(self):
        Producto.objects.filter(pk=self.producto.pk).update(stock=0)
        respuesta = self.client.get(reverse("catalogo"))
        self.assertContains(respuesta, "Torta de prueba")
        self.assertContains(respuesta, "Sin stock")
        self.assertNotContains(respuesta, "Producto inactivo")

    def test_permisos_en_todas_las_rutas(self):
        administrador = get_user_model().objects.create_user(
            "revision_admin", is_staff=True, is_superuser=True
        )
        self.client.force_login(administrador)
        ruta_admin = reverse("admin:catalogo_producto_change", args=[self.producto.pk])
        self.assertContains(self.client.get(ruta_admin), "Gestión de productos")
        self.assertEqual(self.client.post(ruta_admin, self.datos(stock=99)).status_code, 403)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 2)
        self.client.logout()
        rutas = [reverse("gestion"), reverse("nuevo")] + [
            reverse(n, args=[self.producto.pk])
            for n in ["detalle", "editar", "eliminar"]
        ]
        for ruta in rutas:
            self.assertEqual(self.client.get(ruta).status_code, 302)
        self.client.force_login(self.normal)
        for ruta in rutas:
            self.assertEqual(self.client.get(ruta).status_code, 403)
            self.assertEqual(self.client.post(ruta, self.datos()).status_code, 403)
        self.staff.is_active = False
        self.staff.save()
        self.client.force_login(self.staff)
        self.assertNotEqual(self.client.get(reverse("gestion")).status_code, 200)

    def test_get_no_borra_y_404(self):
        self.client.force_login(self.staff)
        self.assertEqual(
            self.client.get(reverse("eliminar", args=[self.producto.pk])).status_code,
            200,
        )
        self.assertTrue(Producto.objects.filter(pk=self.producto.pk).exists())
        for nombre in ["detalle", "editar", "eliminar"]:
            self.assertEqual(
                self.client.get(reverse(nombre, args=[99999])).status_code, 404
            )

    def test_csrf_en_mutaciones_y_logout(self):
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.staff)
        for ruta in [
            reverse("nuevo"),
            reverse("editar", args=[self.producto.pk]),
            reverse("eliminar", args=[self.producto.pk]),
            reverse("logout"),
        ]:
            self.assertEqual(cliente.post(ruta, self.datos()).status_code, 403)
        cliente.get(reverse("nuevo"))
        token = cliente.cookies["csrftoken"].value
        self.assertEqual(
            cliente.post(
                reverse("nuevo"), self.datos(), HTTP_X_CSRFTOKEN=token
            ).status_code,
            302,
        )

    def test_login_logout_y_next_seguro(self):
        response = self.client.post(
            reverse("login") + "?next=https://malicioso.invalid/",
            {"username": "personal", "password": "ClaveSoloDePrueba!92"},
        )
        self.assertRedirects(response, reverse("gestion"))
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        self.assertRedirects(self.client.post(reverse("logout")), reverse("inicio"))
        self.assertNotIn("_auth_user_id", self.client.session)
        response = self.client.post(
            reverse("login"),
            {"username": "visitante", "password": "ClaveSoloDePrueba!92"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        response = self.client.post(
            reverse("login") + "?next=/gestion/productos/nuevo/",
            {"username": "personal", "password": "ClaveSoloDePrueba!92"},
        )
        self.assertRedirects(response, reverse("nuevo"))

    def test_filtros_paginacion_y_valor_antes_de_paginar(self):
        for i in range(8):
            Producto.objects.create(
                codigo=f"FILTRO-{i}",
                nombre=f"Especial {i}",
                precio=Decimal("0.10"),
                stock=3,
                categoria=self.cat,
            )
        parametros = {"q": "FILTRO", "categoria": str(self.cat.pk), "page": 2}
        response = self.client.get(reverse("catalogo"), parametros)
        self.assertEqual(response.context["page_obj"].paginator.count, 8)
        self.assertEqual(len(response.context["page_obj"]), 2)
        self.assertContains(
            response, f"q=FILTRO&amp;categoria={self.cat.pk}&amp;page=1"
        )
        self.client.force_login(self.staff)
        response = self.client.get(reverse("gestion"), parametros)
        self.assertEqual(response.context["total"], Decimal("2.40"))
        self.assertContains(
            self.client.get(reverse("gestion"), {"q": "OCULTO"}), "Producto inactivo"
        )
        self.assertEqual(
            self.client.get(reverse("catalogo"), {"q": "no-existe"})
            .context["page_obj"]
            .paginator.count,
            0,
        )

    def test_demo_idempotente_conserva_existentes(self):
        call_command("cargar_demo", stdout=StringIO())
        p = Producto.objects.get(codigo="DEMO-01")
        p.nombre = "Registro conservado"
        p.save()
        call_command("cargar_demo", stdout=StringIO())
        self.assertEqual(Producto.objects.filter(codigo__startswith="DEMO-").count(), 8)
        p.refresh_from_db()
        self.assertEqual(p.nombre, "Registro conservado")
