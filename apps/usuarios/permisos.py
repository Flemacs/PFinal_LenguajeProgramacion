"""Roles del sistema y control de acceso por rol.

Autor: Emerson Flores Calsina.

Los roles salen de la guía (ACT01 Empleado, ACT02 Administrador, ACT03 Cliente) más el
Repartidor que exige CU08 Gestionar Entregas. Se reutilizan las cuentas de Django: el
modelo de usuario original no se modifica, el rol se guarda en PerfilUsuario.
"""

from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied

# S13, p. 24: desempaquetado de una tupla; los nombres de rol son constantes.
CLIENTE, EMPLEADO, ADMINISTRADOR, REPARTIDOR = (
    "Cliente",
    "Empleado",
    "Administrador",
    "Repartidor",
)
ROLES = (CLIENTE, EMPLEADO, ADMINISTRADOR, REPARTIDOR)
ROLES_PERSONAL = (EMPLEADO, ADMINISTRADOR)


def rol_de(usuario):
    """Devuelve el nombre del rol del usuario o None si no ha iniciado sesión.

    Las cuentas creadas antes de esta ampliación no tienen perfil: el superusuario se
    trata como Administrador y el personal (is_staff) sin perfil como Empleado.
    """
    if not usuario.is_authenticated:
        return None
    if usuario.is_superuser:
        return ADMINISTRADOR
    # RelatedObjectDoesNotExist hereda de AttributeError: getattr devuelve None.
    perfil = getattr(usuario, "perfil", None)
    if perfil is not None:
        return perfil.rol.nombre
    # S12, p. 22: expresión condicional (operador ternario).
    return EMPLEADO if usuario.is_staff else CLIENTE


def rol_required(*roles, login_url="usuarios:ingresar"):
    """Decorador parametrizado: exige que el rol del usuario esté en `roles`.

    S14, pp. 19-20: las funciones son objetos de primera clase y *args empaqueta los
    roles en una tupla. Los visitantes van al acceso; los demás reciben 403.
    """

    def decorador(vista):
        @wraps(vista)
        def envoltura(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path(), login_url)
            # S11, p. 21: `or` evalúa en cortocircuito; rol_de no se consulta si está inactivo.
            if not request.user.is_active or rol_de(request.user) not in roles:
                raise PermissionDenied
            return vista(request, *args, **kwargs)

        return envoltura

    return decorador


# Atajos reutilizados por las aplicaciones de la ampliación.
cliente_required = rol_required(CLIENTE)
personal_rol_required = rol_required(*ROLES_PERSONAL)
administrador_required = rol_required(ADMINISTRADOR)
repartidor_required = rol_required(REPARTIDOR)


def es_administrador(usuario):
    return rol_de(usuario) == ADMINISTRADOR
