"""Formularios de la tienda. Autor: Emerson Flores Calsina."""

import uuid
from datetime import timedelta

from django import forms
from django.forms import inlineformset_factory
from django.utils import timezone

from apps.usuarios.models import Distrito
from .funciones import BIZCOCHOS, COBERTURAS, DIAS_ANTICIPACION, EXTRAS, RELLENOS, TAMANOS, opciones
from .models import (
    FichaProducto,
    InfoPedido,
    MensajeContacto,
    Presentacion,
    Promocion,
    Sabor,
    SolicitudPersonalizada,
)


class CheckoutForm(forms.Form):
    """CU01, pasos 3 y 5: método de entrega, método de pago y código de promoción."""

    tipo_entrega = forms.ChoiceField(
        label="¿Cómo recibes tu pedido?",
        choices=InfoPedido.TipoEntrega.choices,
        widget=forms.RadioSelect,
        initial=InfoPedido.TipoEntrega.DELIVERY,
    )
    direccion = forms.CharField(
        label="Dirección de entrega", required=False, widget=forms.Textarea(attrs={"rows": 2})
    )
    distrito = forms.ModelChoiceField(
        Distrito.objects.all(), required=False, empty_label="Seleccione un distrito"
    )
    metodo_pago = forms.ChoiceField(
        label="Método de pago", choices=InfoPedido.MetodoPago.choices, widget=forms.RadioSelect
    )
    numero_tarjeta = forms.CharField(
        label="Número de tarjeta", required=False, max_length=23,
        widget=forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "cc-number"}),
    )
    vencimiento = forms.CharField(
        label="Vencimiento (MM/AA)", required=False, max_length=5,
        widget=forms.TextInput(attrs={"placeholder": "MM/AA", "autocomplete": "cc-exp"}),
    )
    cvv = forms.CharField(
        label="CVV", required=False, max_length=4,
        widget=forms.PasswordInput(attrs={"inputmode": "numeric", "autocomplete": "cc-csc"}),
    )
    celular = forms.CharField(
        label="Celular con el que pagaste", required=False, max_length=15,
        widget=forms.TextInput(attrs={"inputmode": "tel", "placeholder": "9xx xxx xxx"}),
    )
    operacion = forms.CharField(
        label="Número de operación", required=False, max_length=15,
        help_text="Aparece en la constancia de Yape después de pagar.",
        widget=forms.TextInput(attrs={"inputmode": "numeric"}),
    )
    paga_con = forms.DecimalField(
        label="¿Con cuánto pagarás? (opcional, para el vuelto)",
        required=False, min_value=0, max_digits=10, decimal_places=2,
    )
    codigo_promocion = forms.CharField(label="Código de promoción", required=False, max_length=30)
    observaciones = forms.CharField(
        label="Indicaciones (opcional)", required=False, max_length=500,
        widget=forms.Textarea(attrs={"rows": 2, "placeholder": "Dedicatoria, referencia de la casa…"}),
    )
    token = forms.UUIDField(widget=forms.HiddenInput, initial=uuid.uuid4)

    def clean(self):
        datos = super().clean()
        if datos.get("tipo_entrega") == InfoPedido.TipoEntrega.DELIVERY:
            if not (datos.get("direccion") or "").strip():
                self.add_error("direccion", "Indique la dirección para el delivery.")
            if not datos.get("distrito"):
                self.add_error("distrito", "Seleccione el distrito de entrega.")
        return datos

    def datos_pago(self):
        """Diccionario con los campos que necesita validar_pago (S14, p. 16)."""
        campos = ("numero_tarjeta", "vencimiento", "cvv", "celular", "operacion", "paga_con")
        return {c: self.cleaned_data.get(c) for c in campos}


class ContactoForm(forms.ModelForm):
    class Meta:
        model = MensajeContacto
        fields = ["nombre", "correo", "telefono", "motivo", "asunto"]
        widgets = {
            "asunto": forms.Textarea(attrs={"rows": 5, "placeholder": "Cuéntanos en qué podemos ayudarte…"}),
            "telefono": forms.TextInput(attrs={"inputmode": "tel", "placeholder": "9xx xxx xxx"}),
        }
        labels = {"nombre": "Nombre completo", "correo": "Correo electrónico", "telefono": "Teléfono (opcional)", "motivo": "Motivo"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["motivo"].initial = MensajeContacto.Motivo.CONSULTA

    def clean_nombre(self):
        return " ".join(self.cleaned_data["nombre"].split())


class PromocionForm(forms.ModelForm):
    class Meta:
        model = Promocion
        fields = ["codigo", "nombre", "descuento", "fecha_inicio", "fecha_fin", "activa"]
        widgets = {
            "fecha_inicio": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "fecha_fin": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "descuento": forms.NumberInput(attrs={"step": "0.01", "min": "0.01", "max": "90"}),
        }
        help_texts = {"codigo": "Se guarda en mayúsculas y sin espacios, por ejemplo VERANO10."}

    def clean_codigo(self):
        from .funciones import normalizar_codigo

        return normalizar_codigo(self.cleaned_data["codigo"])



class SolicitudPersonalizadaForm(forms.ModelForm):
    """Diseño de una torta a medida. El precio estimado lo calcula el servidor, no el formulario."""

    tamano = forms.ChoiceField(label="Tamaño y porciones", choices=opciones(TAMANOS))
    bizcocho = forms.ChoiceField(choices=opciones(BIZCOCHOS), widget=forms.RadioSelect, initial="vainilla")
    relleno = forms.ChoiceField(choices=opciones(RELLENOS), widget=forms.RadioSelect, initial="manjar")
    cobertura = forms.ChoiceField(choices=opciones(COBERTURAS), widget=forms.RadioSelect, initial="chantilly")
    extras = forms.MultipleChoiceField(
        label="Detalles adicionales", choices=opciones(EXTRAS), required=False, widget=forms.CheckboxSelectMultiple
    )

    class Meta:
        model = SolicitudPersonalizada
        fields = [
            "nombre", "telefono", "correo", "ocasion", "fecha_evento", "tamano", "bizcocho", "relleno",
            "cobertura", "extras", "colores", "dedicatoria", "detalles", "referencia",
        ]
        widgets = {
            "fecha_evento": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "detalles": forms.Textarea(attrs={"rows": 4, "placeholder": "Estilo, número de pisos, alergias, hora de entrega…"}),
            "colores": forms.TextInput(attrs={"placeholder": "Ej.: rosa pastel y dorado, temática de jardín"}),
            "dedicatoria": forms.TextInput(attrs={"placeholder": "Ej.: ¡Feliz cumpleaños, Ana!"}),
            "referencia": forms.URLInput(attrs={"placeholder": "https://… (Instagram, Pinterest, Drive)"}),
            "telefono": forms.TextInput(attrs={"inputmode": "tel", "placeholder": "9xx xxx xxx"}),
        }
        labels = {"correo": "Correo (opcional)", "referencia": "Foto de referencia (enlace, opcional)"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        minimo = timezone.localdate() + timedelta(days=DIAS_ANTICIPACION)
        self.fields["fecha_evento"].widget.attrs["min"] = minimo.isoformat()
        self.fields["fecha_evento"].help_text = f"Pedimos al menos {DIAS_ANTICIPACION} días de anticipación."

    def clean_fecha_evento(self):
        fecha = self.cleaned_data["fecha_evento"]
        if fecha < timezone.localdate() + timedelta(days=DIAS_ANTICIPACION):
            raise forms.ValidationError(f"Elige una fecha con al menos {DIAS_ANTICIPACION} días de anticipación.")
        if fecha > timezone.localdate() + timedelta(days=365):
            raise forms.ValidationError("Recibimos pedidos con hasta un año de anticipación.")
        return fecha

    def clean_telefono(self):
        from .funciones import solo_digitos

        telefono = self.cleaned_data["telefono"]
        if len(solo_digitos(telefono)) < 6:
            raise forms.ValidationError("Ingresa un teléfono o WhatsApp válido.")
        return telefono


class CotizacionForm(forms.ModelForm):
    """El personal responde una solicitud personalizada."""

    class Meta:
        model = SolicitudPersonalizada
        fields = ["estado", "precio_cotizado", "respuesta"]
        widgets = {"respuesta": forms.Textarea(attrs={"rows": 4})}
        labels = {"precio_cotizado": "Precio cotizado (S/)"}

    def clean(self):
        datos = super().clean()
        if datos.get("estado") == SolicitudPersonalizada.Estado.COTIZADA and not datos.get("precio_cotizado"):
            self.add_error("precio_cotizado", "Indica el precio para enviar la cotización.")
        return datos


class FichaProductoForm(forms.ModelForm):
    class Meta:
        model = FichaProducto
        fields = ["etiqueta", "ingredientes", "alergenos", "anticipacion"]
        widgets = {"ingredientes": forms.Textarea(attrs={"rows": 2})}


# S15, p. 25: fábricas de formularios en serie a partir de la clase del modelo.
PresentacionesFormSet = inlineformset_factory(
    FichaProducto, Presentacion, fields=["nombre", "porciones", "precio", "orden"], extra=2, can_delete=True
)
SaboresFormSet = inlineformset_factory(FichaProducto, Sabor, fields=["nombre"], extra=2, can_delete=True)
