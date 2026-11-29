"""Formularios de registro, acceso y gestión de usuarios. Autor: Emerson Flores Calsina."""

from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator

from .models import Distrito, PerfilUsuario
from .permisos import ADMINISTRADOR, CLIENTE, EMPLEADO, ROLES
from .servicios import crear_cliente_con_cuenta, es_personal, obtener_rol

Usuario = get_user_model()

VALIDA_TELEFONO = RegexValidator(
    r"\A\+?[0-9 ()-]{6,20}\Z", "Ingrese un teléfono válido de 6 a 20 caracteres."
)


def limpiar_nombre(texto):
    """S12, pp. 15 y 18: split y join normalizan espacios; title da formato de nombre propio."""
    return " ".join(texto.split()).title()


def usuario_valido(texto):
    """S12, p. 17: isalnum valida letras y números; se permiten además punto y guion bajo."""
    return bool(texto) and texto.replace("_", "").replace(".", "").isalnum()


class RegistroClienteForm(forms.Form):
    """Página de registro de la guía (4.6.1.2): cuenta de acceso y datos de contacto."""

    nombres = forms.CharField(max_length=80)
    apellidos = forms.CharField(max_length=80)
    correo = forms.EmailField(label="Correo electrónico")
    usuario = forms.CharField(max_length=150, label="Usuario")
    telefono = forms.CharField(max_length=20, label="Teléfono", validators=[VALIDA_TELEFONO])
    direccion = forms.CharField(
        label="Dirección (opcional)", required=False, widget=forms.Textarea(attrs={"rows": 2})
    )
    distrito = forms.ModelChoiceField(
        Distrito.objects.all(), required=False, empty_label="Seleccione un distrito"
    )
    password1 = forms.CharField(label="Contraseña", widget=forms.PasswordInput)
    password2 = forms.CharField(label="Repetir la contraseña", widget=forms.PasswordInput)

    def clean_nombres(self):
        return limpiar_nombre(self.cleaned_data["nombres"])

    def clean_apellidos(self):
        return limpiar_nombre(self.cleaned_data["apellidos"])

    def clean_usuario(self):
        usuario = self.cleaned_data["usuario"].strip()
        if not usuario_valido(usuario):
            raise ValidationError("Use solo letras, números, punto o guion bajo.")
        if Usuario.objects.filter(username__iexact=usuario).exists():
            raise ValidationError("Ese usuario ya está en uso.")
        return usuario

    def clean_correo(self):
        correo = self.cleaned_data["correo"].strip().lower()
        # Extensión de CU07: evitar correos electrónicos duplicados.
        if Usuario.objects.filter(email__iexact=correo).exists():
            raise ValidationError("Ese correo ya está registrado.")
        return correo

    def clean(self):
        datos = super().clean()
        p1, p2 = datos.get("password1"), datos.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Las contraseñas no coinciden.")
        elif p1:
            candidato = Usuario(username=datos.get("usuario", ""), email=datos.get("correo", ""))
            try:
                password_validation.validate_password(p1, candidato)
            except ValidationError as error:
                self.add_error("password1", error)
        return datos

    def save(self):
        return crear_cliente_con_cuenta(self.cleaned_data)


# S15, p. 25: herencia; se reutiliza la validación de credenciales de Django.
class AccesoForm(AuthenticationForm):
    """Página de inicio de sesión de la guía (4.6.1.1): acepta usuario o correo."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Usuario o correo"

    def clean(self):
        identificador = (self.data.get("username") or "").strip()
        if "@" in identificador:
            coincidencias = list(Usuario.objects.filter(email__iexact=identificador)[:2])
            if len(coincidencias) == 1:  # con dos cuentas iguales no se adivina cuál es
                self.cleaned_data["username"] = coincidencias[0].get_username()
        return super().clean()


class UsuarioForm(forms.Form):
    """Alta y modificación de cuentas por el administrador (CU07 Gestionar Usuarios)."""

    username = forms.CharField(max_length=150, label="Usuario")
    first_name = forms.CharField(max_length=80, label="Nombres")
    last_name = forms.CharField(max_length=80, label="Apellidos")
    email = forms.EmailField(label="Correo electrónico")
    rol = forms.ChoiceField(choices=[(r, r) for r in ROLES])
    dni = forms.CharField(
        max_length=8,
        required=False,
        label="DNI (opcional)",
        validators=[RegexValidator(r"\A[0-9]{8}\Z", "El DNI tiene 8 dígitos.")],
    )
    telefono = forms.CharField(
        max_length=20, required=False, validators=[VALIDA_TELEFONO], label="Teléfono (opcional)"
    )
    genero = forms.ChoiceField(
        choices=[("", "Sin indicar")] + list(PerfilUsuario.Genero.choices),
        required=False,
        label="Género",
    )
    edad = forms.IntegerField(min_value=14, max_value=100, required=False, label="Edad (opcional)")
    salario = forms.DecimalField(
        min_value=0, max_digits=10, decimal_places=2, required=False, label="Salario (opcional)"
    )
    activo = forms.BooleanField(required=False, initial=True, label="Cuenta activa")
    password = forms.CharField(
        required=False,
        widget=forms.PasswordInput,
        label="Contraseña",
        help_text="Obligatoria al crear; al editar, déjela vacía para conservarla.",
    )

    def __init__(self, *args, instance=None, solicitante=None, **kwargs):
        self.instance = instance
        self.solicitante = solicitante
        if instance is not None and not args and "initial" not in kwargs:
            kwargs["initial"] = self._iniciales(instance)
        super().__init__(*args, **kwargs)

    @staticmethod
    def _iniciales(usuario):
        """S15, p. 17: método estático; arma el diccionario inicial desde la cuenta y su perfil."""
        perfil = getattr(usuario, "perfil", None)
        rol = perfil.rol.nombre if perfil else (EMPLEADO if usuario.is_staff else CLIENTE)
        if usuario.is_superuser:
            rol = ADMINISTRADOR
        return {
            "username": usuario.username,
            "first_name": usuario.first_name,
            "last_name": usuario.last_name,
            "email": usuario.email,
            "rol": rol,
            "dni": perfil.dni if perfil else "",
            "telefono": perfil.telefono if perfil else "",
            "genero": perfil.genero if perfil else "",
            "edad": perfil.edad if perfil else None,
            "salario": perfil.salario if perfil else None,
            "activo": usuario.is_active,
        }

    def clean_username(self):
        nombre = self.cleaned_data["username"].strip()
        if not usuario_valido(nombre):
            raise ValidationError("Use solo letras, números, punto o guion bajo.")
        otros = Usuario.objects.filter(username__iexact=nombre)
        if self.instance is not None:
            otros = otros.exclude(pk=self.instance.pk)
        if otros.exists():
            raise ValidationError("Ese usuario ya está en uso.")
        return nombre

    def clean_email(self):
        correo = self.cleaned_data["email"].strip().lower()
        otros = Usuario.objects.filter(email__iexact=correo)
        if self.instance is not None:
            otros = otros.exclude(pk=self.instance.pk)
        if otros.exists():
            raise ValidationError("Ese correo ya pertenece a otro usuario.")
        return correo

    def clean_dni(self):
        dni = self.cleaned_data["dni"]
        if not dni:
            return dni
        otros = PerfilUsuario.objects.filter(dni=dni)
        if self.instance is not None:
            otros = otros.exclude(usuario=self.instance)
        if otros.exists():
            raise ValidationError("Ese DNI ya pertenece a otro usuario.")
        return dni

    def clean(self):
        datos = super().clean()
        clave = datos.get("password")
        if self.instance is None and not clave:
            self.add_error("password", "Defina una contraseña para la nueva cuenta.")
        elif clave:
            try:
                password_validation.validate_password(clave)
            except ValidationError as error:
                self.add_error("password", error)
        # El administrador no puede dejarse sin acceso a sí mismo por descuido.
        if self.instance is not None and self.solicitante is not None:
            if self.instance.pk == self.solicitante.pk:
                if not datos.get("activo"):
                    self.add_error("activo", "No puede desactivar su propia cuenta.")
                if datos.get("rol") != ADMINISTRADOR:
                    self.add_error("rol", "No puede quitarse a sí mismo el rol de administrador.")
        if self.instance is not None and self.instance.is_superuser and datos.get("rol") != ADMINISTRADOR:
            self.add_error("rol", "Un superusuario siempre es Administrador.")
        return datos

    def save(self):
        d = self.cleaned_data
        usuario = self.instance or Usuario()
        usuario.username = d["username"]
        usuario.first_name = d["first_name"]
        usuario.last_name = d["last_name"]
        usuario.email = d["email"]
        usuario.is_active = d["activo"]
        # Solo Empleado y Administrador entran a Gestión; Cliente y Repartidor no.
        usuario.is_staff = es_personal(d["rol"]) or usuario.is_superuser
        if d["password"]:
            usuario.set_password(d["password"])
        elif self.instance is None:
            usuario.set_unusable_password()
        usuario.save()
        perfil = getattr(usuario, "perfil", None) or PerfilUsuario(usuario=usuario)
        perfil.rol = obtener_rol(d["rol"])
        perfil.dni = d["dni"]
        perfil.telefono = d["telefono"]
        perfil.genero = d["genero"]
        perfil.edad = d["edad"]
        perfil.salario = d["salario"]
        perfil.full_clean(exclude=["cliente", "distrito"])
        perfil.save()
        return usuario
