"""Páginas de acceso, registro y gestión de usuarios. Autor: Emerson Flores Calsina."""

from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.views import LoginView
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render, resolve_url
from django.views.decorators.http import require_http_methods

from apps.catalogo.funciones import limpiar_busqueda
from .forms import AccesoForm, RegistroClienteForm, UsuarioForm
from .permisos import ROLES, administrador_required, rol_de

Usuario = get_user_model()


def destino_por_rol(usuario):
    """S12, pp. 23-24: match elige la página inicial según el rol (patrón comodín _)."""
    match rol_de(usuario):
        case "Repartidor":
            return resolve_url("entregas:mis_entregas")
        case "Empleado" | "Administrador":
            return resolve_url("gestion")
        case _:
            return resolve_url("tienda:tienda")


class IngresarView(LoginView):
    """Inicio de sesión de todos los roles; cada uno llega a su espacio de trabajo."""

    template_name = "usuarios/ingresar.html"
    authentication_form = AccesoForm
    redirect_authenticated_user = True

    def get_default_redirect_url(self):
        return destino_por_rol(self.request.user)


@require_http_methods(["GET", "POST"])
def registro(request):
    """Registro público de clientes: crea la cuenta y abre la sesión."""
    if request.user.is_authenticated:
        return redirect(destino_por_rol(request.user))
    form = RegistroClienteForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        usuario = form.save()
        login(request, usuario, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(request, "Cuenta creada. ¡Bienvenido a Mistianos!")
        return redirect(request.GET.get("next") or "tienda:tienda")
    return render(request, "usuarios/registro.html", {"form": form})


@administrador_required
@require_http_methods(["GET"])
def usuarios(request):
    """CU07, pasos 1-2: lista de usuarios con búsqueda y filtro por rol."""
    q = limpiar_busqueda(request.GET.get("q", ""))
    rol = request.GET.get("rol", "")
    datos = Usuario.objects.select_related("perfil__rol").order_by("username")
    if q:
        datos = datos.filter(
            Q(username__icontains=q)
            | Q(first_name__icontains=q)
            | Q(last_name__icontains=q)
            | Q(email__icontains=q)
        )
    if rol in ROLES:
        datos = [u for u in datos if rol_de(u) == rol]  # el rol puede venir del perfil o de is_staff
    else:
        rol = ""
    filtros = request.GET.copy()
    filtros.pop("page", None)
    pagina = Paginator(datos, 10).get_page(request.GET.get("page"))
    # S14, p. 10: lista por comprensión de tuplas (usuario, rol calculado).
    filas = [(u, rol_de(u)) for u in pagina]
    return render(
        request,
        "usuarios/usuarios.html",
        {
            "page_obj": pagina,
            "filas": filas,
            "q": q,
            "rol": rol,
            "roles": ROLES,
            "filtros": filtros.urlencode(),
        },
    )


@administrador_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def usuario_form(request, pk=None):
    """CU07, pasos 4-5 y 7-8: crear o modificar; solo se guarda mediante POST."""
    instancia = get_object_or_404(Usuario, pk=pk) if pk else None
    form = UsuarioForm(
        request.POST if request.method == "POST" else None,
        instance=instancia,
        solicitante=request.user,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Usuario actualizado." if pk else "Usuario creado.")
        return redirect("usuarios:lista")
    return render(request, "usuarios/usuario_form.html", {"form": form, "usuario": instancia})


@administrador_required
@require_http_methods(["GET", "POST"])
def usuario_eliminar(request, pk):
    """CU07, paso 6: GET pide confirmación; cancelar vuelve a la lista sin cambios."""
    usuario = get_object_or_404(Usuario, pk=pk)
    if request.method == "POST":
        if usuario.pk == request.user.pk or usuario.is_superuser:
            messages.error(request, "Esta cuenta no se puede eliminar desde aquí.")
        else:
            try:
                usuario.delete()
            except ProtectedError:
                messages.error(
                    request,
                    "El usuario tiene entregas registradas. Desactívelo en lugar de eliminarlo.",
                )
            else:
                messages.success(request, "Usuario eliminado.")
        return redirect("usuarios:lista")
    return render(request, "usuarios/usuario_eliminar.html", {"usuario": usuario})
