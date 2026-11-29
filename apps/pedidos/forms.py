"""Formularios del personal. Autor: Kevin Santiago Morales Zúñiga."""

import uuid
from django import forms
from django.forms import formset_factory, BaseFormSet
from apps.catalogo.models import Producto
from .models import Cliente, Pedido


class ClienteForm(forms.ModelForm):
    class Meta:
        model = Cliente
        fields = ["nombres", "apellidos", "telefono", "correo", "direccion"]
        labels = {"correo": "Correo (opcional)", "direccion": "Dirección (opcional)"}
        widgets = {"direccion": forms.Textarea(attrs={"rows": 2})}

    def clean_telefono(self):
        telefono = self.cleaned_data["telefono"]
        if sum(caracter.isdecimal() for caracter in telefono) < 6:
            raise forms.ValidationError("El teléfono debe contener al menos seis dígitos.")
        return telefono


class PedidoForm(forms.Form):
    cliente = forms.ModelChoiceField(
        queryset=Cliente.objects.all(), empty_label="Seleccione un cliente"
    )
    observaciones = forms.CharField(
        label="Observaciones (opcional)",
        required=False,
        widget=forms.Textarea(attrs={"rows": 2}),
    )
    token = forms.UUIDField(widget=forms.HiddenInput, initial=uuid.uuid4)


class LineaForm(forms.Form):
    producto = forms.ModelChoiceField(
        queryset=Producto.objects.filter(activo=True, stock__gt=0),
        empty_label="Seleccione un producto",
    )
    cantidad = forms.IntegerField(min_value=1, max_value=2147483647)


class BaseLineas(BaseFormSet):
    def clean(self):
        if any(self.errors):
            return
        productos = [
            f.cleaned_data["producto"].pk for f in self.forms if f.cleaned_data
        ]
        if len(set(productos)) != len(productos):
            raise forms.ValidationError("Seleccione cada producto una sola vez.")


LineasFormSet = formset_factory(
    LineaForm,
    formset=BaseLineas,
    extra=4,
    min_num=1,
    validate_min=True,
    max_num=20,
    validate_max=True,
    absolute_max=20,
)


class EstadoForm(forms.Form):
    estado = forms.ChoiceField(choices=Pedido.Estado.choices)


class ConsultaLogicaForm(forms.Form):
    cantidad = forms.IntegerField(min_value=1, max_value=2147483647, initial=1)
