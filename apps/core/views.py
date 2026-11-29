"""Autor: Kevin Santiago Morales Zúñiga."""

from django.shortcuts import render
from apps.catalogo.models import Producto


def inicio(request):
    """Muestra una selección de hasta tres productos visibles en el catálogo."""
    return render(
        request,
        "core/inicio.html",
        {
            "productos": Producto.objects.filter(activo=True).select_related(
                "categoria"
            )[:3]
        },
    )
