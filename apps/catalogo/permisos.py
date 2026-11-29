"""Control de acceso del personal. Autor: Kevin Santiago Morales Zúñiga."""

from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied


def personal_required(view):
    """Exige personal activo; redirige visitantes y deniega usuarios sin permiso."""

    # S14, p. 19: recibe y devuelve funciones como objetos de primera clase.
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not (request.user.is_active and request.user.is_staff):
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapped
