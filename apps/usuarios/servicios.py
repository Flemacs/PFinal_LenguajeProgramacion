"""Altas de cuentas y consultas de roles. Autor: Emerson Flores Calsina."""

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q

from apps.pedidos.models import Cliente
from .models import PerfilUsuario, Rol
from .permisos import ADMINISTRADOR, CLIENTE, EMPLEADO, REPARTIDOR

Usuario = get_user_model()


def obtener_rol(nombre):
    """Devuelve el rol; lo crea si falta (por ejemplo, en una base de pruebas vacía)."""
    return Rol.objects.get_or_create(nombre=nombre)[0]


def es_personal(rol):
    """Empleado y Administrador usan las páginas de Gestión originales, que exigen is_staff."""
    return rol in (EMPLEADO, ADMINISTRADOR)


def usuarios_con_rol(nombre):
    """Cuentas activas con el rol indicado (el superusuario cuenta como Administrador)."""
    filtro = Q(perfil__rol__nombre=nombre)
    if nombre == ADMINISTRADOR:
        filtro |= Q(is_superuser=True)
    return Usuario.objects.filter(filtro, is_active=True).distinct()


def repartidores_activos():
    return usuarios_con_rol(REPARTIDOR).order_by("first_name", "username")


@transaction.atomic
def crear_cliente_con_cuenta(datos):
    """Crea la cuenta, el cliente de pedidos y el perfil con rol Cliente en una transacción."""
    usuario = Usuario.objects.create_user(
        username=datos["usuario"],
        email=datos["correo"],
        password=datos["password1"],
        first_name=datos["nombres"],
        last_name=datos["apellidos"],
    )
    cliente = Cliente.objects.create(
        nombres=datos["nombres"],
        apellidos=datos["apellidos"],
        telefono=datos["telefono"],
        correo=datos["correo"],
        direccion=datos.get("direccion", ""),
    )
    PerfilUsuario.objects.create(
        usuario=usuario,
        rol=obtener_rol(CLIENTE),
        cliente=cliente,
        telefono=datos["telefono"],
        distrito=datos.get("distrito"),
    )
    return usuario


def cliente_de(usuario):
    """Cliente de pedidos enlazado a la cuenta; si falta, se crea con los datos de la cuenta."""
    perfil = getattr(usuario, "perfil", None)
    if perfil is not None and perfil.cliente_id:
        return perfil.cliente
    telefono = perfil.telefono if perfil is not None and perfil.telefono else "000000"
    cliente = Cliente.objects.create(
        nombres=usuario.first_name or usuario.get_username(),
        apellidos=usuario.last_name or "-",
        telefono=telefono,
        correo=usuario.email,
    )
    if perfil is None:
        perfil = PerfilUsuario(usuario=usuario, rol=obtener_rol(CLIENTE))
    perfil.cliente = cliente
    perfil.save()
    return cliente


def usuario_de_cliente(cliente):
    """Cuenta de acceso del cliente de pedidos, o None si fue registrado por el personal."""
    perfil = PerfilUsuario.objects.select_related("usuario").filter(cliente=cliente).first()
    return perfil.usuario if perfil else None
