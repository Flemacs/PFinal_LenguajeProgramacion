"""Inicio de sesión con correo electrónico. Autor: Emerson Flores Calsina.

Permite escribir el correo en lugar del usuario en cualquier formulario de acceso,
también en «Acceso del personal» del proyecto original, sin modificar ese formulario.
Las validaciones de Django (contraseña, cuenta activa, is_staff en el acceso del personal)
siguen aplicándose igual.
"""

from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


# S15, pp. 23 y 25: herencia y sobrescritura del método authenticate.
class CorreoBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or "@" not in username or password is None:
            return None  # sin «@» lo resuelve el backend normal por nombre de usuario
        Usuario = get_user_model()
        coincidencias = list(Usuario.objects.filter(email__iexact=username.strip())[:2])
        if len(coincidencias) != 1:  # correo inexistente o repetido: no se adivina la cuenta
            Usuario().set_password(password)  # mismo tiempo de respuesta que un intento real
            return None
        usuario = coincidencias[0]
        if usuario.check_password(password) and self.user_can_authenticate(usuario):
            return usuario
        return None
