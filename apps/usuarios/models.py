"""Roles, distritos y perfil de usuario. Autor: Emerson Flores Calsina.

Corresponden a las tablas Rol, Distrito y Usuario del modelo lógico de la guía.
"""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models import Q


class Distrito(models.Model):
    """Distrito usado en la dirección del cliente y en las entregas a domicilio."""

    nombre = models.CharField(max_length=80, unique=True)

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Rol(models.Model):
    """Puesto dentro del sistema; define las páginas a las que accede la cuenta."""

    nombre = models.CharField(max_length=30, unique=True)
    puesto = models.CharField(max_length=120, blank=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name_plural = "roles"

    def __str__(self):
        return self.nombre


# S15, pp. 14 y 25: la clase hereda de models.Model y agrega atributos propios.
class PerfilUsuario(models.Model):
    """Datos de la tabla Usuario de la guía que la cuenta de Django no tiene."""

    class Genero(models.TextChoices):
        FEMENINO = "F", "Femenino"
        MASCULINO = "M", "Masculino"
        OTRO = "O", "Otro / prefiere no decir"

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="perfil"
    )
    rol = models.ForeignKey(Rol, on_delete=models.PROTECT, related_name="perfiles")
    # El cliente de pedidos original se reutiliza: el perfil solo enlaza la cuenta con él.
    cliente = models.OneToOneField(
        "pedidos.Cliente",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="perfil",
    )
    dni = models.CharField(
        "DNI",
        max_length=8,
        blank=True,
        validators=[RegexValidator(r"\A[0-9]{8}\Z", "El DNI tiene 8 dígitos.")],
    )
    telefono = models.CharField("teléfono", max_length=20, blank=True)
    distrito = models.ForeignKey(Distrito, null=True, blank=True, on_delete=models.SET_NULL)
    genero = models.CharField("género", max_length=1, choices=Genero.choices, blank=True)
    edad = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(14), MaxValueValidator(100)],
    )
    salario = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
        help_text="Solo para el personal y los repartidores.",
    )

    class Meta:
        verbose_name = "perfil de usuario"
        verbose_name_plural = "perfiles de usuario"
        constraints = [
            # Un DNI no se repite, pero varios perfiles pueden dejarlo vacío.
            models.UniqueConstraint(fields=["dni"], condition=~Q(dni=""), name="perfil_dni_unico"),
            models.CheckConstraint(
                condition=Q(salario__isnull=True) | Q(salario__gte=0),
                name="perfil_salario_no_negativo",
            ),
        ]

    def __str__(self):
        return f"{self.usuario.get_username()} · {self.rol}"
