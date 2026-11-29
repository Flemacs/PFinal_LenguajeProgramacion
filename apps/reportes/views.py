"""Páginas de reportes (CU06). Autor: Emerson Flores Calsina."""

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_http_methods

from apps.usuarios.permisos import administrador_required
from .forms import ParametrosForm
from .models import Reporte, TipoReporte
from .servicios import a_csv, a_json, generar


@administrador_required
@require_http_methods(["GET"])
def inicio(request):
    """CU06, pasos 1-2: tipos de reportes disponibles y últimos reportes generados."""
    return render(
        request,
        "reportes/inicio.html",
        {"tipos": TipoReporte.objects.all(), "recientes": Reporte.objects.select_related("tipo", "usuario")[:10]},
    )


@administrador_required
@require_http_methods(["GET"])
def generar_reporte(request, codigo):
    """CU06, pasos 3-7: parámetros, generación, vista en pantalla y descarga."""
    tipo = get_object_or_404(TipoReporte, codigo=codigo)  # paso 3: tipo no disponible → 404
    enviado = "generar" in request.GET or "formato" in request.GET
    form = None
    inicio = fin = None
    resultado = None
    if tipo.requiere_fechas:
        form = ParametrosForm(request.GET if enviado else None, initial=ParametrosForm.valores_iniciales())
        if enviado and form.is_valid():  # paso 5: sin parámetros válidos no se genera
            inicio, fin = form.cleaned_data["inicio"], form.cleaned_data["fin"]
    listo = enviado and (form is None or form.is_valid())
    if listo:
        formato = request.GET.get("formato", "")
        resultado = generar(tipo, usuario=request.user, inicio=inicio, fin=fin, guardar=not formato)
        if formato in ("csv", "json") and resultado.filas:
            contenido = a_csv(resultado) if formato == "csv" else a_json(resultado)
            tipo_mime = "text/csv; charset=utf-8" if formato == "csv" else "application/json; charset=utf-8"
            respuesta = HttpResponse(contenido, content_type=tipo_mime)
            sufijo = f"-{inicio:%Y%m%d}-{fin:%Y%m%d}" if inicio else ""
            respuesta["Content-Disposition"] = f'attachment; filename="{tipo.codigo}{sufijo}.{formato}"'
            return respuesta
        if not resultado.filas:
            messages.info(request, "No hay información disponible para los parámetros elegidos.")  # paso 6
    return render(
        request,
        "reportes/reporte.html",
        {"tipo": tipo, "form": form, "resultado": resultado, "consulta": request.GET.urlencode()},
    )
