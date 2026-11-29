"""Procesador de contexto del encabezado. Autor: Emerson Flores Calsina.

Pone a disposición de todas las plantillas el rol, las unidades del carrito y las
notificaciones sin leer, para mostrarlos en la navegación.
"""

from apps.usuarios.permisos import rol_de
from .carrito import Carrito


def tienda(request):
    usuario = getattr(request, "user", None)
    rol = rol_de(usuario) if usuario is not None else None
    sin_leer = usuario.notificaciones.filter(leida=False).count() if rol else 0
    unidades = len(Carrito(request)) if hasattr(request, "session") else 0
    return {"rol_actual": rol, "carrito_unidades": unidades, "notificaciones_sin_leer": sin_leer}
