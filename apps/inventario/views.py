"""Páginas de inventario (CU05). Autor: Emerson Flores Calsina."""

import numpy as np
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from apps.catalogo.funciones import limpiar_busqueda, valor_stock
from apps.catalogo.models import Producto
from apps.usuarios.permisos import personal_rol_required
from .forms import InventarioForm, MovimientoForm, ProveedorForm
from .logica import productos_a_reponer
from .models import Inventario, MovimientoInventario, Proveedor
from .servicios import STOCK_MINIMO_POR_DEFECTO, registrar_movimiento


def _resumen(filas):
    """S16, pp. 18 y 24-25: arreglos NumPy, máscara booleana y suma vectorizada."""
    if not filas:
        return {"unidades": 0, "productos": 0, "bajo_minimo": 0, "promedio": 0}
    stock = np.array([f["producto"].stock for f in filas], dtype=np.int64)
    minimo = np.array([f["minimo"] for f in filas], dtype=np.int64)
    return {
        "unidades": int(stock.sum()),
        "productos": int(stock.size),
        "bajo_minimo": int((stock <= minimo).sum()),
        "promedio": round(float(stock.mean()), 1),
    }


@personal_rol_required
@require_http_methods(["GET"])
def inventario(request):
    """CU05, pasos 7-8: productos con su stock, mínimo, proveedor y alerta de reposición."""
    q = limpiar_busqueda(request.GET.get("q", ""))
    solo_bajo = request.GET.get("bajo") == "1"
    productos = Producto.objects.select_related("categoria", "inventario__proveedor").order_by("nombre")
    if q:
        productos = productos.filter(Q(nombre__icontains=q) | Q(codigo__icontains=q))
    productos = list(productos)
    minimos = {
        p.pk: (p.inventario.stock_minimo if hasattr(p, "inventario") else STOCK_MINIMO_POR_DEFECTO)
        for p in productos
    }
    reponer, agotados = productos_a_reponer(
        [{"id": p.pk, "activo": p.activo, "stock": p.stock, "minimo": minimos[p.pk]} for p in productos]
    )
    filas = [
        {
            "producto": p,
            "minimo": minimos[p.pk],
            "proveedor": p.inventario.proveedor if hasattr(p, "inventario") else None,
            "reponer": p.pk in reponer,
            "agotado": p.pk in agotados,
        }
        for p in productos
    ]
    if solo_bajo:
        filas = [f for f in filas if f["reponer"]]
    resumen = _resumen(filas)
    resumen["valor"] = valor_stock((f["producto"].precio, f["producto"].stock) for f in filas)
    filtros = request.GET.copy()
    filtros.pop("page", None)
    return render(
        request,
        "inventario/inventario.html",
        {
            "page_obj": Paginator(filas, 15).get_page(request.GET.get("page")),
            "q": q,
            "solo_bajo": solo_bajo,
            "resumen": resumen,
            "filtros": filtros.urlencode(),
        },
    )


@personal_rol_required
@require_http_methods(["GET", "POST"])
def inventario_editar(request, producto_id):
    """Asigna el proveedor y el stock mínimo de un producto."""
    producto = get_object_or_404(Producto, pk=producto_id)
    registro, _ = Inventario.objects.get_or_create(producto=producto)
    form = InventarioForm(request.POST if request.method == "POST" else None, instance=registro)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Datos de inventario actualizados.")
        return redirect("inventario:inventario")
    return render(request, "inventario/inventario_form.html", {"form": form, "producto": producto})


@personal_rol_required
@require_http_methods(["GET", "POST"])
def movimiento_nuevo(request):
    """CU05, pasos 9-12: registra entrada, salida o ajuste del stock."""
    inicial = {"producto": request.GET.get("producto")} if request.GET.get("producto", "").isdecimal() else {}
    form = MovimientoForm(request.POST if request.method == "POST" else None, initial=inicial)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            movimiento = registrar_movimiento(
                usuario=request.user,
                producto_id=d["producto"].pk,
                tipo=d["tipo"],
                cantidad=d["cantidad"],
                motivo=d["motivo"],
            )
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(
                request,
                f"Movimiento registrado. {movimiento.producto.nombre} queda con {movimiento.stock_resultante} unidades.",
            )
            return redirect("inventario:inventario")
    return render(request, "inventario/movimiento_form.html", {"form": form})


@personal_rol_required
@require_http_methods(["GET"])
def movimientos(request):
    """Historial de inventario con filtros por producto y tipo."""
    datos = MovimientoInventario.objects.select_related("producto", "usuario")
    producto = request.GET.get("producto", "")
    tipo = request.GET.get("tipo", "")
    if producto.isdecimal() and len(producto) < 19:
        datos = datos.filter(producto_id=int(producto))
    if tipo in MovimientoInventario.Tipo.values:
        datos = datos.filter(tipo=tipo)
    filtros = request.GET.copy()
    filtros.pop("page", None)
    return render(
        request,
        "inventario/movimientos.html",
        {
            "page_obj": Paginator(datos, 20).get_page(request.GET.get("page")),
            "productos": Producto.objects.order_by("nombre"),
            "tipos": MovimientoInventario.Tipo.choices,
            "producto": producto,
            "tipo": tipo,
            "filtros": filtros.urlencode(),
        },
    )


@personal_rol_required
@require_http_methods(["GET"])
def proveedores(request):
    return render(request, "inventario/proveedores.html", {"proveedores": Proveedor.objects.all()})


@personal_rol_required
@require_http_methods(["GET", "POST"])
def proveedor_form(request, pk=None):
    proveedor = get_object_or_404(Proveedor, pk=pk) if pk else None
    form = ProveedorForm(request.POST if request.method == "POST" else None, instance=proveedor)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Proveedor guardado.")
        return redirect("inventario:proveedores")
    return render(request, "inventario/proveedor_form.html", {"form": form, "proveedor": proveedor})


@personal_rol_required
@require_http_methods(["GET", "POST"])
def proveedor_eliminar(request, pk):
    proveedor = get_object_or_404(Proveedor, pk=pk)
    if request.method == "POST":
        try:
            proveedor.delete()
        except ProtectedError:
            messages.error(request, "No se pudo eliminar el proveedor.")
        else:
            messages.success(request, "Proveedor eliminado; sus productos quedan sin proveedor asignado.")
        return redirect("inventario:proveedores")
    return render(request, "inventario/proveedor_eliminar.html", {"proveedor": proveedor})
