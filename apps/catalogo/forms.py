"""Autor: Kevin Santiago Morales Zúñiga."""

from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError

from .models import Producto


class AccesoPersonalForm(AuthenticationForm):
    """Reutiliza las contraseñas seguras de Django y exige una cuenta de personal."""

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not user.is_staff:
            raise ValidationError(
                "El acceso está reservado al personal autorizado.", code="sin_permiso"
            )


# S15, p. 25: herencia para reutilizar la validación del formulario de Django.
class ProductoForm(forms.ModelForm):
    """Valida los campos editables antes de crear o actualizar el producto."""

    class Meta:
        model = Producto
        fields = [
            "codigo",
            "nombre",
            "categoria",
            "descripcion",
            "precio",
            "stock",
            "activo",
        ]
        labels = {"descripcion": "Descripción (opcional)"}
        widgets = {
            "descripcion": forms.Textarea(attrs={"rows": 3}),
            "precio": forms.NumberInput(attrs={"step": "0.01", "min": "0.01"}),
            "stock": forms.NumberInput(attrs={"min": "0"}),
        }

    def clean_codigo(self):
        return self.cleaned_data["codigo"].strip().upper()
