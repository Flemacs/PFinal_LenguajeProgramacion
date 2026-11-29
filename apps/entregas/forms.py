"""Formularios de entregas. Autor: Emerson Flores Calsina."""

from django import forms
from django.contrib.auth import get_user_model


class RepartidorChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return obj.get_full_name() or obj.get_username()


class AsignarForm(forms.Form):
    repartidor = RepartidorChoiceField(
        queryset=get_user_model().objects.none(), empty_label="Seleccione un repartidor disponible"
    )
    placa = forms.CharField(label="Placa del vehículo (opcional)", required=False, max_length=8)
    tiempo_estimado = forms.IntegerField(label="Tiempo estimado (minutos)", min_value=5, max_value=240)

    def __init__(self, *args, disponibles=(), **kwargs):
        super().__init__(*args, **kwargs)
        ids = [r.pk for r in disponibles]
        self.fields["repartidor"].queryset = get_user_model().objects.filter(pk__in=ids).order_by("first_name", "username")


class IncidenciaForm(forms.Form):
    motivo = forms.CharField(label="¿Qué ocurrió?", max_length=200)
