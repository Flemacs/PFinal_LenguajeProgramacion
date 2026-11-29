"""Parámetros de los reportes. Autor: Emerson Flores Calsina."""

from datetime import timedelta

from django import forms
from django.utils import timezone


class ParametrosForm(forms.Form):
    inicio = forms.DateField(label="Desde", widget=forms.DateInput(attrs={"type": "date"}))
    fin = forms.DateField(label="Hasta", widget=forms.DateInput(attrs={"type": "date"}))

    @classmethod
    def valores_iniciales(cls):
        """Últimos 30 días como sugerencia (S15, p. 17: método de clase)."""
        hoy = timezone.localdate()
        return {"inicio": hoy - timedelta(days=29), "fin": hoy}

    def clean(self):
        datos = super().clean()
        inicio, fin = datos.get("inicio"), datos.get("fin")
        if inicio and fin:
            if fin < inicio:
                self.add_error("fin", "La fecha final no puede ser anterior a la inicial.")
            elif (fin - inicio).days > 366:
                self.add_error("fin", "El rango máximo es de un año.")
        return datos
