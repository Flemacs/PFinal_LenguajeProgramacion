"""Vistas del catálogo y gestión. Autor: Kevin Santiago Morales Zúñiga. Colaborador: Juan Velasquez."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .forms import ProductoForm
from .analisis import resumir_catalogo
from .funciones import limpiar_busqueda, valor_stock
from .models import Categoria, Producto
from .permisos import personal_required


def _listado(request, gestion=False):
    """Aplica búsqueda y categoría; conserva los filtros al cambiar de página."""
    productos = Producto.objects.select_related("categoria").all()
    if not gestion:
        productos = productos.filter(activo=True)

    q = limpiar_busqueda(request.GET.get("q", ""))
    # S12, pp. 18-19: limpieza de cadenas y condiciones para aplicar filtros.
    categoria = limpiar_busqueda(request.GET.get("categoria", ""))
    if q:
        productos = productos.filter(Q(nombre__icontains=q) | Q(codigo__icontains=q))
    if categoria.isdecimal() and len(categoria) < 19:
        productos = productos.filter(categoria_id=int(categoria))

    # Se calcula sobre todos los resultados, antes de dividirlos en páginas.
    total = valor_stock(productos.values_list("precio", "stock")) if gestion else None
    resumen = None
    if gestion:
        # S14, pp. 10 y 16: lista de diccionarios; S16-S17: análisis de existencias.
        registros = [
            {
                "codigo": p.codigo,
                "categoria": p.categoria.nombre,
                "stock": p.stock,
                "activo": p.activo,
            }
            for p in productos
        ]
        resumen = resumir_catalogo(registros)
    filtros = request.GET.copy()
    filtros.pop("page", None)

    return render(
        request,
        "catalogo/listado.html",
        {
            "page_obj": Paginator(productos, 6).get_page(request.GET.get("page")),
            "categorias": Categoria.objects.all(),
            "q": q,
            "categoria": categoria,
            "gestion": gestion,
            "total": total,
            "resumen": resumen,
            "filtros": filtros.urlencode(),
        },
    )


@require_http_methods(["GET"])
def catalogo(request):
    return _listado(request)


@personal_required
@require_http_methods(["GET"])
def gestion(request):
    return _listado(request, gestion=True)


@personal_required
@require_http_methods(["GET"])
def detalle(request, pk):
    return render(
        request,
        "catalogo/detalle.html",
        {"producto": get_object_or_404(Producto, pk=pk)},
    )


@personal_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def producto_form(request, pk=None):
    """Comparte el formulario de registro y edición; guarda únicamente mediante POST."""
    consulta = (
        Producto.objects.select_for_update()
        if request.method == "POST"
        else Producto.objects.all()
    )
    producto = get_object_or_404(consulta, pk=pk) if pk else None
    form = ProductoForm(
        request.POST if request.method == "POST" else None, instance=producto
    )
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except (IntegrityError, ValidationError):
            # Una escritura concurrente puede ocupar el código después de validar.
            form.add_error(
                None,
                "No se pudo guardar. Revise el código único y los valores ingresados.",
            )
        else:
            messages.success(
                request, "Producto actualizado." if pk else "Producto registrado."
            )
            return redirect("gestion")
    return render(
        request,
        "catalogo/form.html",
        {"form": form, "producto": producto, "hay_categorias": Categoria.objects.exists()},
    )


@personal_required
@require_http_methods(["GET", "POST"])
def eliminar(request, pk):
    """Consultar muestra la confirmación; enviar el formulario elimina el producto."""
    producto = get_object_or_404(Producto, pk=pk)
    if request.method == "POST":
        try:
            producto.delete()
        except ProtectedError:
            messages.error(
                request,
                "No se puede eliminar un producto con pedidos. Puede desactivarlo.",
            )
        else:
            messages.success(request, "Producto eliminado.")
        return redirect("gestion")
    return render(request, "catalogo/eliminar.html", {"producto": producto})
