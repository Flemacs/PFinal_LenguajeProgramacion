"""Páginas de entregas (CU08). Autor: Emerson Flores Calsina."""

import numpy as np
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from apps.pedidos.models import Pedido
from apps.pedidos.servicios import cambiar_estado
from apps.usuarios.permisos import administrador_required, repartidor_required
from .forms import AsignarForm, IncidenciaForm
from .models import Entrega
from .servicios import (
    asignar_entrega,
    confirmar_entrega,
    iniciar_ruta,
    pedidos_por_asignar,
    repartidores_disponibles,
    reportar_incidencia,
)


def _metricas(entregadas):
    """S16, pp. 18 y 25: duración promedio y porcentaje a tiempo con NumPy."""
    duraciones = np.array([e.duracion_minutos for e in entregadas if e.duracion_minutos is not None], dtype=float)
    estimados = np.array([e.tiempo_estimado for e in entregadas if e.duracion_minutos is not None], dtype=float)
    if duraciones.size == 0:
        return None
    return {
        "promedio": round(float(np.mean(duraciones)), 1),
        "maximo": int(np.max(duraciones)),
        "a_tiempo": round(float(np.mean(duraciones <= estimados) * 100), 1),
        "total": int(duraciones.size),
    }


@administrador_required
@require_http_methods(["GET"])
def panel(request):
    """CU08, pasos 1-2: pedidos por asignar, entregas en curso y últimas terminadas."""
    entregas = Entrega.objects.select_related("pedido__cliente", "repartidor", "pedido__info__distrito")
    terminadas = list(entregas.filter(estado=Entrega.Estado.ENTREGADA)[:50])
    return render(
        request,
        "entregas/panel.html",
        {
            "por_asignar": pedidos_por_asignar(),
            "en_curso": entregas.filter(estado__in=Entrega.EN_CURSO),
            "recientes": entregas.exclude(estado__in=Entrega.EN_CURSO)[:15],
            "disponibles": repartidores_disponibles(),
            "metricas": _metricas(terminadas),
        },
    )


@administrador_required
@require_http_methods(["GET", "POST"])
def asignar(request, pedido_id):
    """CU08, paso 3: elegir repartidor disponible, placa y tiempo estimado."""
    pedido = get_object_or_404(Pedido.objects.select_related("cliente", "info__distrito"), pk=pedido_id)
    disponibles = repartidores_disponibles()
    info = getattr(pedido, "info", None)
    inicial = {"tiempo_estimado": info.tiempo_estimado if info else 45}
    form = AsignarForm(request.POST if request.method == "POST" else None, initial=inicial, disponibles=disponibles)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            asignar_entrega(
                usuario=request.user,
                pedido_id=pedido.pk,
                repartidor=d["repartidor"],
                placa=d["placa"],
                tiempo_estimado=d["tiempo_estimado"],
            )
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, f"Pedido {pedido.pk} asignado a {d['repartidor'].get_full_name() or d['repartidor'].username}.")
            return redirect("entregas:panel")
    return render(
        request,
        "entregas/asignar.html",
        {"pedido": pedido, "info": info, "form": form, "hay_disponibles": bool(disponibles), "entrega": getattr(pedido, "entrega", None)},
    )


@administrador_required
@require_http_methods(["POST"])
def cancelar_pedido(request, pedido_id):
    """Flujo alternativo del paso 6: el administrador cancela; el servicio original repone el stock."""
    try:
        cambiar_estado(usuario=request.user, pedido_id=pedido_id, nuevo_estado=Pedido.Estado.CANCELADO)
    except (ValidationError, PermissionDenied):
        messages.error(request, "No se pudo cancelar el pedido.")
    else:
        messages.success(request, f"Pedido {pedido_id} cancelado y stock repuesto.")
    return redirect("entregas:panel")


@repartidor_required
@require_http_methods(["GET"])
def mis_entregas(request):
    """Página del repartidor: entregas asignadas, en camino e historial."""
    entregas = Entrega.objects.filter(repartidor=request.user).select_related(
        "pedido__cliente", "pedido__info__distrito"
    ).prefetch_related("pedido__detalles__producto")
    return render(
        request,
        "entregas/mis_entregas.html",
        {
            "en_curso": entregas.filter(estado__in=Entrega.EN_CURSO),
            "historial": entregas.exclude(estado__in=Entrega.EN_CURSO)[:20],
            "form_incidencia": IncidenciaForm(),
        },
    )


@repartidor_required
@require_http_methods(["POST"])
def accion(request, pk, que):
    """Salir, entregar o reportar una incidencia sobre una entrega propia."""
    try:
        # S12, pp. 23-24: match con el nombre de la acción recibida en la URL.
        match que:
            case "salir":
                iniciar_ruta(usuario=request.user, entrega_id=pk)
                messages.success(request, "Salida registrada. El cliente fue avisado.")
            case "entregar":
                confirmar_entrega(usuario=request.user, entrega_id=pk)
                messages.success(request, "Entrega confirmada. ¡Buen trabajo!")
            case "incidencia":
                reportar_incidencia(usuario=request.user, entrega_id=pk, motivo=request.POST.get("motivo", ""))
                messages.success(request, "Incidencia reportada al administrador.")
            case _:
                raise ValidationError("Acción no válida.")
    except Entrega.DoesNotExist:
        messages.error(request, "La entrega no existe.")
    except ValidationError as error:
        messages.error(request, error.messages[0])
    return redirect("entregas:mis_entregas")
