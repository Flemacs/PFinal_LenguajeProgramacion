"""Datos de prueba compartidos por las pruebas de la ampliación. Autor: Emerson Flores Calsina.

Funciones pequeñas que crean registros válidos; solo las usan los archivos tests.py.
"""

import uuid
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.catalogo.models import Categoria, Producto
from apps.usuarios.models import Distrito, PerfilUsuario
from apps.usuarios.permisos import ADMINISTRADOR, EMPLEADO, REPARTIDOR
from apps.usuarios.servicios import crear_cliente_con_cuenta, obtener_rol

CLAVE = "Pasteles-Prueba-2026"
Usuario = get_user_model()


def producto(codigo="P-1", nombre="Torta de prueba", precio="50.00", stock=10, categoria=None, activo=True):
    categoria = categoria or Categoria.objects.get_or_create(nombre="Tortas")[0]
    return Producto.objects.create(
        codigo=codigo, nombre=nombre, precio=Decimal(precio), stock=stock, categoria=categoria, activo=activo
    )


def cliente(usuario="cliente1", correo=None):
    return crear_cliente_con_cuenta(
        {
            "usuario": usuario,
            "correo": correo or f"{usuario}@prueba.example",
            "password1": CLAVE,
            "nombres": "Ana",
            "apellidos": "Pérez",
            "telefono": "987654321",
            "direccion": "Calle 1",
            "distrito": distrito(),
        }
    )


def cuenta(usuario, rol, **extra):
    user = Usuario.objects.create_user(
        usuario,
        email=f"{usuario}@prueba.example",
        password=CLAVE,
        first_name=usuario.title(),
        is_staff=rol in (EMPLEADO, ADMINISTRADOR),
        **extra,
    )
    PerfilUsuario.objects.create(usuario=user, rol=obtener_rol(rol))
    return user


def administrador(usuario="admin1"):
    return cuenta(usuario, ADMINISTRADOR)


def empleado(usuario="empleado1"):
    return cuenta(usuario, EMPLEADO)


def repartidor(usuario="repartidor1"):
    return cuenta(usuario, REPARTIDOR)


def distrito():
    return Distrito.objects.get_or_create(nombre="Yanahuara")[0]


def pedido_cliente(usuario, lineas, *, tipo_entrega="delivery", metodo="yape", codigo=""):
    """Registra un pedido de tienda con datos de pago válidos."""
    from apps.tienda.servicios import registrar_pedido_cliente

    return registrar_pedido_cliente(
        usuario=usuario,
        lineas=lineas,
        token=uuid.uuid4(),
        metodo_pago=metodo,
        datos_pago={"celular": "987654321", "operacion": "04512398"},
        tipo_entrega=tipo_entrega,
        direccion="Calle 1" if tipo_entrega == "delivery" else "",
        distrito=distrito() if tipo_entrega == "delivery" else None,
        codigo_promocion=codigo,
    )


def promocion(codigo="PRUEBA10", descuento="10", dias=30, activa=True):
    from apps.tienda.models import Promocion

    hoy = timezone.localdate()
    return Promocion.objects.create(
        codigo=codigo, nombre="Promoción de prueba", descuento=Decimal(descuento),
        fecha_inicio=hoy, fecha_fin=hoy + timedelta(days=dias), activa=activa,
    )
