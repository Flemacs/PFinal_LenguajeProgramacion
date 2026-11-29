"""Pruebas de usuarios, roles y acceso. Autor: Emerson Flores Calsina."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.pedidos.models import Cliente
from apps.tienda import fabricas
from .models import PerfilUsuario, Rol
from .permisos import ADMINISTRADOR, CLIENTE, EMPLEADO, REPARTIDOR, rol_de

Usuario = get_user_model()


class RolesTests(TestCase):
    def test_migracion_crea_los_cuatro_roles(self):
        self.assertEqual(
            set(Rol.objects.values_list("nombre", flat=True)), {CLIENTE, EMPLEADO, ADMINISTRADOR, REPARTIDOR}
        )

    def test_rol_de_cuentas_sin_perfil(self):
        self.assertEqual(rol_de(Usuario.objects.create_superuser("su", "su@x.example", "x")), ADMINISTRADOR)
        self.assertEqual(rol_de(Usuario.objects.create_user("st", is_staff=True)), EMPLEADO)
        self.assertEqual(rol_de(Usuario.objects.create_user("normal")), CLIENTE)

    def test_rol_de_perfil(self):
        self.assertEqual(rol_de(fabricas.repartidor()), REPARTIDOR)


class RegistroYAccesoTests(TestCase):
    def datos(self, **cambios):
        datos = {
            "nombres": "  maría   josé ",
            "apellidos": "quispe",
            "correo": "Maria@Prueba.example",
            "usuario": "maria.q",
            "telefono": "987654321",
            "direccion": "Av. Ejército 100",
            "distrito": fabricas.distrito().pk,
            "password1": fabricas.CLAVE,
            "password2": fabricas.CLAVE,
        }
        datos.update(cambios)
        return datos

    def test_registro_crea_cuenta_cliente_y_perfil(self):
        respuesta = self.client.post(reverse("usuarios:registro"), self.datos())
        self.assertRedirects(respuesta, reverse("tienda:tienda"))
        usuario = Usuario.objects.get(username="maria.q")
        self.assertEqual(usuario.email, "maria@prueba.example")
        self.assertFalse(usuario.is_staff)
        self.assertEqual(usuario.perfil.rol.nombre, CLIENTE)
        self.assertEqual(usuario.perfil.cliente.nombres, "María José")
        self.assertEqual(Cliente.objects.count(), 1)
        self.assertEqual(int(self.client.session["_auth_user_id"]), usuario.pk)

    def test_registro_rechaza_duplicados_y_claves_distintas(self):
        fabricas.cliente("existente", correo="maria@prueba.example")
        respuesta = self.client.post(reverse("usuarios:registro"), self.datos(password2="otra-clave-123"))
        form = respuesta.context["form"]
        self.assertIn("correo", form.errors)
        self.assertIn("password2", form.errors)
        respuesta = self.client.post(reverse("usuarios:registro"), self.datos(usuario="Existente", correo="n@x.example"))
        self.assertIn("usuario", respuesta.context["form"].errors)

    def test_ingreso_con_correo_y_destino_por_rol(self):
        fabricas.cliente("cli")
        fabricas.repartidor("rep")
        fabricas.empleado("emp")
        casos = [
            ("cli@prueba.example", reverse("tienda:tienda")),
            ("rep", reverse("entregas:mis_entregas")),
            ("emp", reverse("gestion")),
        ]
        for identificador, destino in casos:
            with self.subTest(identificador=identificador):
                self.client.logout()
                respuesta = self.client.post(
                    reverse("usuarios:ingresar"), {"username": identificador, "password": fabricas.CLAVE}
                )
                self.assertRedirects(respuesta, destino, fetch_redirect_response=False)


class GestionUsuariosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = fabricas.administrador()
        cls.empleado = fabricas.empleado()

    def test_solo_el_administrador_gestiona_usuarios(self):
        url = reverse("usuarios:lista")
        self.assertRedirects(self.client.get(url), f"{reverse('usuarios:ingresar')}?next={url}")
        self.client.force_login(self.empleado)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(url), self.empleado.username)

    def test_crear_empleado_le_da_acceso_a_gestion(self):
        self.client.force_login(self.admin)
        respuesta = self.client.post(
            reverse("usuarios:nuevo"),
            {
                "username": "nuevo_emp",
                "first_name": "Nuevo",
                "last_name": "Empleado",
                "email": "nuevo@x.example",
                "rol": EMPLEADO,
                "dni": "12345678",
                "activo": "on",
                "password": fabricas.CLAVE,
            },
        )
        self.assertRedirects(respuesta, reverse("usuarios:lista"))
        nuevo = Usuario.objects.get(username="nuevo_emp")
        self.assertTrue(nuevo.is_staff)
        self.assertEqual(nuevo.perfil.dni, "12345678")
        # Cambiar el rol a Repartidor le quita el acceso a Gestión.
        self.client.post(
            reverse("usuarios:editar", args=[nuevo.pk]),
            {"username": "nuevo_emp", "first_name": "N", "last_name": "E", "email": "nuevo@x.example", "rol": REPARTIDOR, "activo": "on"},
        )
        nuevo.refresh_from_db()
        self.assertFalse(nuevo.is_staff)
        self.assertEqual(rol_de(nuevo), REPARTIDOR)
        self.assertTrue(nuevo.check_password(fabricas.CLAVE))  # contraseña vacía la conserva

    def test_validaciones_de_cu07(self):
        self.client.force_login(self.admin)
        PerfilUsuario.objects.filter(usuario=self.empleado).update(dni="87654321")
        respuesta = self.client.post(
            reverse("usuarios:editar", args=[self.admin.pk]),
            {"username": self.admin.username, "first_name": "A", "last_name": "B", "email": self.empleado.email, "rol": EMPLEADO, "dni": "87654321"},
        )
        errores = respuesta.context["form"].errors
        self.assertIn("email", errores)
        self.assertIn("dni", errores)
        self.assertIn("rol", errores)  # no puede quitarse el rol de administrador
        self.assertIn("activo", errores)  # ni desactivarse

    def test_eliminar_pide_confirmacion(self):
        self.client.force_login(self.admin)
        url = reverse("usuarios:eliminar", args=[self.empleado.pk])
        self.assertContains(self.client.get(url), "Confirmar eliminación")
        self.assertTrue(Usuario.objects.filter(pk=self.empleado.pk).exists())
        self.client.post(url)
        self.assertFalse(Usuario.objects.filter(pk=self.empleado.pk).exists())
        self.client.post(reverse("usuarios:eliminar", args=[self.admin.pk]))
        self.assertTrue(Usuario.objects.filter(pk=self.admin.pk).exists())


class AccesoConCorreoTests(TestCase):
    """El correo sirve en el acceso del personal original y en Ingresar. Autor: Emerson Flores Calsina."""

    def test_correo_en_ambos_formularios(self):
        admin = fabricas.administrador()
        for url in (reverse("login"), reverse("usuarios:ingresar")):
            with self.subTest(url=url):
                self.client.logout()
                respuesta = self.client.post(url, {"username": admin.email.upper(), "password": fabricas.CLAVE})
                self.assertRedirects(respuesta, reverse("gestion"), fetch_redirect_response=False)
        self.client.logout()
        cliente = fabricas.cliente()
        respuesta = self.client.post(reverse("login"), {"username": cliente.email, "password": fabricas.CLAVE})
        self.assertContains(respuesta, "reservado al personal")  # la regla original se mantiene
