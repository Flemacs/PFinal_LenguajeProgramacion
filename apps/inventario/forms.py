"""Formularios de inventario. Autor: Emerson Flores Calsina."""

from django import forms

from apps.catalogo.models import Producto
from .models import Inventario, MovimientoInventario, Proveedor

TIPOS_MANUALES = [
    (MovimientoInventario.Tipo.ENTRADA, MovimientoInventario.Tipo.ENTRADA.label),
    (MovimientoInventario.Tipo.SALIDA, MovimientoInventario.Tipo.SALIDA.label),
    (MovimientoInventario.Tipo.AJUSTE, MovimientoInventario.Tipo.AJUSTE.label),
]


class MovimientoForm(forms.Form):
    producto = forms.ModelChoiceField(
        Producto.objects.order_by("nombre"), empty_label="Seleccione un producto"
    )
    tipo = forms.ChoiceField(choices=TIPOS_MANUALES)
    cantidad = forms.IntegerField(
        min_value=0,
        max_value=100000,
        help_text="En un ajuste, escriba la cantidad contada físicamente.",
    )
    motivo = forms.CharField(max_length=200, required=False, label="Motivo (opcional)")


class InventarioForm(forms.ModelForm):
    class Meta:
        model = Inventario
        fields = ["proveedor", "stock_minimo"]


class ProveedorForm(forms.ModelForm):
    class Meta:
        model = Proveedor
        fields = ["nombre", "ruc", "telefono", "email", "direccion"]
        widgets = {"direccion": forms.Textarea(attrs={"rows": 2})}
        labels = {"ruc": "RUC (opcional)", "telefono": "Teléfono (opcional)", "email": "Correo (opcional)", "direccion": "Dirección (opcional)"}
