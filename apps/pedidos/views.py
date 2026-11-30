"""Páginas del personal. Autor: Kevin Santiago Morales Zúñiga. Colaborador: Juan Velasquez."""

import csv

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.db.models import Q
from django.db.models.deletion import ProtectedError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from apps.catalogo.funciones import limpiar_busqueda
from apps.catalogo.models import Producto
from apps.catalogo.permisos import personal_required
from .forms import (
    ClienteForm,
    PedidoForm,
    LineasFormSet,
    EstadoForm,
    ConsultaLogicaForm,
)
from .logica import REGLAS, inferir_disponibilidad
from .models import Cliente, Pedido
from .reportes import PERIODOS, neutralizar_celda, resumen_panel
from .servicios import registrar_pedido, cambiar_estado, estados_siguientes


@personal_required
@require_http_methods(["GET"])
def clientes(request):
    q = limpiar_busqueda(request.GET.get("q", ""))
    datos = Cliente.objects.all()
    if q:
        datos = datos.filter(
            Q(nombres__icontains=q)
            | Q(apellidos__icontains=q)
            | Q(telefono__icontains=q)
        )
    filtros = request.GET.copy()
    filtros.pop("page", None)
    return render(
        request,
        "pedidos/clientes.html",
        {
            "page_obj": Paginator(datos, 10).get_page(request.GET.get("page")),
            "q": q,
            "filtros": filtros.urlencode(),
        },
    )


@personal_required
@require_http_methods(["GET", "POST"])
def cliente_form(request, pk=None):
    cliente = get_object_or_404(Cliente, pk=pk) if pk else None
    form = ClienteForm(
        request.POST if request.method == "POST" else None, instance=cliente
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Cliente guardado correctamente.")
        return redirect("clientes")
    return render(
        request, "pedidos/cliente_form.html", {"form": form, "cliente": cliente}
    )


@personal_required
@require_http_methods(["GET", "POST"])
def cliente_eliminar(request, pk):
    cliente = get_object_or_404(Cliente, pk=pk)
    if request.method == "POST":
        try:
            cliente.delete()
        except ProtectedError:
            messages.error(
                request, "No se puede eliminar un cliente con pedidos registrados."
            )
        else:
            messages.success(request, "Cliente eliminado.")
        return redirect("clientes")
    return render(request, "pedidos/cliente_eliminar.html", {"cliente": cliente})


def _pedidos_filtrados(request):
    """Aplica el filtro de estado compartido por el listado y la exportación."""
    datos = Pedido.objects.select_related("cliente", "creado_por").prefetch_related(
        "detalles__producto"
    )
    estado = request.GET.get("estado", "")
    if estado in Pedido.Estado.values:
        datos = datos.filter(estado=estado)
    else:
        estado = ""
    return datos, estado


@personal_required
@require_http_methods(["GET"])
def pedidos(request):
    datos, estado = _pedidos_filtrados(request)
    filtros = request.GET.copy()
    filtros.pop("page", None)
    return render(
        request,
        "pedidos/listado.html",
        {
            "page_obj": Paginator(datos, 10).get_page(request.GET.get("page")),
            "estados": Pedido.Estado.choices,
            "estado": estado,
            "filtros": filtros.urlencode(),
        },
    )


@personal_required
@require_http_methods(["GET", "POST"])
def pedido_nuevo(request):
    datos = request.POST if request.method == "POST" else None
    form = PedidoForm(datos)
    lineas = LineasFormSet(datos, prefix="lineas")
    if request.method == "POST":
        valido = form.is_valid()
        valido_lineas = lineas.is_valid()
        if valido and valido_lineas:
            pares = [
                (f.cleaned_data["producto"].pk, f.cleaned_data["cantidad"])
                for f in lineas
                if f.cleaned_data
            ]
            try:
                pedido = registrar_pedido(
                    usuario=request.user,
                    cliente_id=form.cleaned_data["cliente"].pk,
                    lineas=pares,
                    token=form.cleaned_data["token"],
                    observaciones=form.cleaned_data["observaciones"],
                )
            except ValidationError as error:
                form.add_error(None, error)
            except (IntegrityError, Cliente.DoesNotExist):
                form.add_error(
                    None,
                    "No se pudo registrar. Actualice la página y revise los datos.",
                )
            else:
                messages.success(
                    request, f"Pedido {pedido.pk} registrado. Stock reservado."
                )
                return redirect("pedido_detalle", pk=pedido.pk)
    hay_clientes = Cliente.objects.exists()
    hay_productos = Producto.objects.filter(activo=True, stock__gt=0).exists()
    return render(
        request,
        "pedidos/nuevo.html",
        {
            "form": form,
            "lineas": lineas,
            "hay_clientes": hay_clientes,
            "hay_productos": hay_productos,
            "puede_registrar": hay_clientes and hay_productos,
        },
    )


@personal_required
@require_http_methods(["GET", "POST"])
def pedido_detalle(request, pk):
    pedido = get_object_or_404(
        Pedido.objects.select_related("cliente", "creado_por").prefetch_related(
            "detalles__producto"
        ),
        pk=pk,
    )
    form = EstadoForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            cambiar_estado(
                usuario=request.user,
                pedido_id=pedido.pk,
                nuevo_estado=form.cleaned_data["estado"],
            )
        except ValidationError as error:
            form.add_error(None, error)
        except IntegrityError:
            form.add_error(
                None, "No se pudo actualizar el stock; revise las cantidades actuales."
            )
        else:
            messages.success(request, "Estado actualizado.")
            return redirect("pedido_detalle", pk=pk)
    siguientes = estados_siguientes(pedido.estado)
    form.fields["estado"].choices = [
        (e, t) for e, t in Pedido.Estado.choices if e in siguientes
    ]
    return render(
        request,
        "pedidos/detalle.html",
        {
            "pedido": pedido,
            "form": form,
            "puede_cambiar": bool(siguientes),
        },
    )


@personal_required
@require_http_methods(["GET"])
def consulta_logica(request):
    # Corrige: otros parámetros en la URL ya no vuelven obligatoria la cantidad.
    form = ConsultaLogicaForm(request.GET if "cantidad" in request.GET else {"cantidad": 1})
    resultados = []
    if form.is_valid():
        productos = list(Producto.objects.select_related("categoria").all())
        hechos = [{"id": p.pk, "stock": p.stock, "activo": p.activo} for p in productos]
        inferencia = inferir_disponibilidad(hechos, form.cleaned_data["cantidad"])
        for p in productos:
            resultados.append(
                {
                    "producto": p,
                    "disponible": p.pk in inferencia["disponibles"],
                    "cubre": p.pk in inferencia["cubren"],
                }
            )
    return render(
        request,
        "pedidos/logica.html",
        {"form": form, "resultados": resultados, "reglas": REGLAS},
    )


@personal_required
@require_http_methods(["GET"])
def panel(request):
    """Resumen de pedidos, ingresos, productos más vendidos y stock bajo."""
    dias = request.GET.get("periodo", "")
    dias = int(dias) if dias in {str(d) for d in PERIODOS} else None
    umbral = request.GET.get("umbral", "3")
    umbral = int(umbral) if umbral.isascii() and umbral.isdecimal() and int(umbral) <= 1000 else 3
    return render(
        request,
        "pedidos/panel.html",
        {
            "datos": resumen_panel(dias=dias, umbral=umbral),
            "periodos": PERIODOS,
            "periodo": dias,
            "umbral": umbral,
        },
    )


@personal_required
@require_http_methods(["GET"])
def pedidos_exportar(request):
    """Descarga los pedidos (con el filtro de estado vigente) como CSV para Excel."""
    datos, estado = _pedidos_filtrados(request)
    respuesta = HttpResponse(content_type="text/csv; charset=utf-8")
    sufijo = f"-{estado}" if estado else ""
    respuesta["Content-Disposition"] = f'attachment; filename="pedidos{sufijo}.csv"'
    respuesta.write("\ufeff")  # BOM: Excel reconoce las tildes en UTF-8.
    escritor = csv.writer(respuesta, delimiter=";")
    escritor.writerow(
        ["pedido", "fecha", "cliente", "estado", "productos", "total", "observaciones"]
    )
    for pedido in datos:
        productos = "; ".join(
            f"{d.producto.codigo} x{d.cantidad}" for d in pedido.detalles.all()
        )
        escritor.writerow(
            [
                pedido.pk,
                timezone.localtime(pedido.fecha).strftime("%Y-%m-%d %H:%M"),
                neutralizar_celda(str(pedido.cliente)),
                pedido.get_estado_display(),
                productos,
                f"{pedido.total:.2f}",
                neutralizar_celda(pedido.observaciones),
            ]
        )
    return respuesta
