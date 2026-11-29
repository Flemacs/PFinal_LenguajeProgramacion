"""Datos de la tienda en línea. Autor: Emerson Flores Calsina.

Tablas de la guía: Promocion, PedidoEntrega (aquí InfoPedido, que completa al Pedido
original sin modificarlo), HistorialEstadoPedido, más Notificacion y MensajeContacto.
"""

from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from apps.catalogo.models import Producto
from apps.pedidos.models import DetallePedido, Pedido
from apps.usuarios.models import Distrito
from .funciones import normalizar_codigo, numero_boleta


class Promocion(models.Model):
    """Descuento porcentual con código, válido dentro de un rango de fechas."""

    codigo = models.CharField(
        "código",
        max_length=20,
        unique=True,
        validators=[RegexValidator(r"\A[A-Z0-9-]+\Z", "Use letras A–Z, números o guion.")],
        error_messages={"unique": "Ya existe una promoción con este código."},
    )
    nombre = models.CharField(max_length=100)
    descuento = models.DecimalField(
        "descuento (%)",
        max_digits=5,
        decimal_places=2,
        validators=[
            MinValueValidator(Decimal("0.01"), "El descuento debe ser mayor que cero."),
            MaxValueValidator(Decimal("90"), "El descuento máximo es 90 %."),
        ],
    )
    fecha_inicio = models.DateField("fecha de inicio")
    fecha_fin = models.DateField("fecha de fin")
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ["-fecha_inicio", "codigo"]
        verbose_name = "promoción"
        verbose_name_plural = "promociones"
        constraints = [
            models.CheckConstraint(
                condition=Q(fecha_fin__gte=F("fecha_inicio")), name="promocion_fechas_validas"
            ),
            models.CheckConstraint(
                condition=Q(descuento__gt=0) & Q(descuento__lte=90),
                name="promocion_descuento_valido",
            ),
        ]

    def clean(self):
        if self.fecha_inicio and self.fecha_fin and self.fecha_fin < self.fecha_inicio:
            from django.core.exceptions import ValidationError

            raise ValidationError({"fecha_fin": "La fecha de fin no puede ser anterior al inicio."})

    def save(self, *args, **kwargs):
        # S15, p. 23: sobrescritura de save para normalizar y validar siempre.
        self.codigo = normalizar_codigo(self.codigo)
        self.full_clean()
        super().save(*args, **kwargs)

    def vigente(self, hoy=None):
        """Activa y con la fecha de hoy dentro del rango (comparación encadenada)."""
        hoy = hoy or timezone.localdate()
        return self.activa and self.fecha_inicio <= hoy <= self.fecha_fin

    def __str__(self):
        return f"{self.codigo} · {self.descuento} %"


class MensajeContacto(models.Model):
    """Consulta enviada desde la página Contáctanos (guía 4.6.1.7)."""

    class Motivo(models.TextChoices):
        CONSULTA = "consulta", "Consulta general"
        PEDIDO = "pedido", "Pedido o evento especial"
        ENTREGA = "entrega", "Estado de una entrega"
        RECLAMO = "reclamo", "Reclamo o sugerencia"

    nombre = models.CharField(max_length=100)
    correo = models.EmailField()
    telefono = models.CharField("teléfono", max_length=20, blank=True)
    motivo = models.CharField(max_length=20, choices=Motivo.choices, default=Motivo.CONSULTA)
    asunto = models.TextField("mensaje", max_length=1000)
    fecha = models.DateTimeField(auto_now_add=True)
    atendido = models.BooleanField(default=False)

    class Meta:
        ordering = ["atendido", "-fecha", "-pk"]
        verbose_name = "mensaje de contacto"
        verbose_name_plural = "mensajes de contacto"

    def __str__(self):
        return f"{self.nombre} · {self.correo}"


class InfoPedido(models.Model):
    """Pago, entrega y promoción de un pedido hecho en la tienda (tabla PedidoEntrega)."""

    class MetodoPago(models.TextChoices):
        EFECTIVO = "efectivo", "Efectivo contra entrega"
        YAPE = "yape", "Yape"
        TARJETA = "tarjeta", "Tarjeta de crédito o débito"

    class TipoEntrega(models.TextChoices):
        DELIVERY = "delivery", "Delivery a domicilio"
        RECOJO = "recojo", "Recojo en tienda"

    pedido = models.OneToOneField(Pedido, on_delete=models.CASCADE, related_name="info")
    metodo_pago = models.CharField("método de pago", max_length=20, choices=MetodoPago.choices)
    referencia_pago = models.CharField(
        max_length=60, blank=True, help_text="Solo los últimos dígitos; nunca la tarjeta completa."
    )
    tipo_entrega = models.CharField(
        "tipo de entrega", max_length=20, choices=TipoEntrega.choices, default=TipoEntrega.DELIVERY
    )
    direccion_entrega = models.TextField("dirección de entrega", blank=True)
    distrito = models.ForeignKey(Distrito, null=True, blank=True, on_delete=models.SET_NULL)
    promocion = models.ForeignKey(Promocion, null=True, blank=True, on_delete=models.SET_NULL)
    descuento = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, validators=[MinValueValidator(0)]
    )
    vuelto = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, validators=[MinValueValidator(0)]
    )
    tiempo_estimado = models.PositiveSmallIntegerField("tiempo estimado (min)", default=45)

    class Meta:
        verbose_name = "información de pedido en línea"
        verbose_name_plural = "información de pedidos en línea"
        constraints = [
            models.CheckConstraint(condition=Q(descuento__gte=0), name="info_descuento_no_negativo"),
            models.CheckConstraint(condition=Q(vuelto__gte=0), name="info_vuelto_no_negativo"),
            models.CheckConstraint(
                condition=Q(tipo_entrega="recojo") | ~Q(direccion_entrega=""),
                name="info_delivery_con_direccion",
            ),
        ]

    @property
    def boleta(self):
        """El número de boleta se deriva del pedido; no se duplica en la tabla."""
        return numero_boleta(self.pedido_id)

    @property
    def total_a_pagar(self):
        return self.pedido.total - self.descuento

    def __str__(self):
        return f"Pedido {self.pedido_id} · {self.get_tipo_entrega_display()}"


class HistorialEstadoPedido(models.Model):
    """Cada cambio de estado de un pedido (tabla HistorialEstadoPedido de la guía)."""

    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name="historial")
    fecha = models.DateTimeField(auto_now_add=True)
    estado_anterior = models.CharField(max_length=20, blank=True)
    estado_actual = models.CharField(max_length=20)

    class Meta:
        ordering = ["fecha", "pk"]
        verbose_name = "historial de estado"
        verbose_name_plural = "historial de estados"

    @staticmethod
    def etiqueta(valor):
        return Pedido.Estado(valor).label if valor in Pedido.Estado.values else "—"

    @property
    def anterior_display(self):
        return self.etiqueta(self.estado_anterior)

    @property
    def actual_display(self):
        return self.etiqueta(self.estado_actual)

    def __str__(self):
        return f"Pedido {self.pedido_id}: {self.anterior_display} → {self.actual_display}"


class Notificacion(models.Model):
    """Aviso dentro del sistema (extensión «Notificar al cliente» de CU02 y alertas de CU05)."""

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notificaciones"
    )
    pedido = models.ForeignKey(Pedido, null=True, blank=True, on_delete=models.CASCADE)
    mensaje = models.CharField(max_length=200)
    enlace = models.CharField(max_length=200, blank=True)
    fecha = models.DateTimeField(auto_now_add=True)
    leida = models.BooleanField(default=False)

    class Meta:
        ordering = ["leida", "-fecha", "-pk"]
        verbose_name = "notificación"
        verbose_name_plural = "notificaciones"
        indexes = [models.Index(fields=["usuario", "leida"], name="notif_usuario_leida")]

    def __str__(self):
        return self.mensaje


# ---------------------------------------------------------------- características del producto
# El modelo Producto original no se modifica: su ficha, tamaños y sabores viven aquí.


class FichaProducto(models.Model):
    """Información comercial adicional de un producto del catálogo."""

    producto = models.OneToOneField(Producto, on_delete=models.CASCADE, related_name="ficha")
    etiqueta = models.CharField(
        max_length=40, blank=True, help_text="Sello opcional de la tarjeta, por ejemplo «Clásico arequipeño»."
    )
    ingredientes = models.TextField(blank=True)
    alergenos = models.CharField("alérgenos", max_length=200, blank=True)
    anticipacion = models.PositiveSmallIntegerField(
        "horas de anticipación", default=0, help_text="0 si se entrega el mismo día."
    )

    class Meta:
        verbose_name = "ficha de producto"
        verbose_name_plural = "fichas de producto"

    def __str__(self):
        return f"Ficha de {self.producto.nombre}"


class Presentacion(models.Model):
    """Tamaño o formato de venta; cada uno tiene su propio precio (por ejemplo, 20 cm o 24 cm)."""

    ficha = models.ForeignKey(FichaProducto, on_delete=models.CASCADE, related_name="presentaciones")
    nombre = models.CharField(max_length=40)
    porciones = models.CharField(max_length=60, blank=True)
    precio = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    orden = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["orden", "precio", "pk"]
        verbose_name = "presentación"
        verbose_name_plural = "presentaciones"
        constraints = [
            models.UniqueConstraint(fields=["ficha", "nombre"], name="presentacion_unica"),
            models.CheckConstraint(condition=Q(precio__gt=0), name="presentacion_precio_positivo"),
        ]

    def __str__(self):
        return f"{self.nombre} · S/ {self.precio}"


class Sabor(models.Model):
    """Sabor o relleno que el cliente puede elegir para un producto."""

    ficha = models.ForeignKey(FichaProducto, on_delete=models.CASCADE, related_name="sabores")
    nombre = models.CharField(max_length=60)

    class Meta:
        ordering = ["pk"]
        verbose_name_plural = "sabores"
        constraints = [models.UniqueConstraint(fields=["ficha", "nombre"], name="sabor_unico")]

    def __str__(self):
        return self.nombre


class OpcionDetalle(models.Model):
    """Opciones elegidas para una línea del pedido. Se copian como texto: son históricas."""

    detalle = models.OneToOneField(DetallePedido, on_delete=models.CASCADE, related_name="opcion")
    presentacion = models.CharField("tamaño", max_length=40, blank=True)
    porciones = models.CharField(max_length=60, blank=True)
    sabor = models.CharField(max_length=60, blank=True)
    dedicatoria = models.CharField(max_length=60, blank=True)

    class Meta:
        verbose_name = "opción del detalle"
        verbose_name_plural = "opciones de los detalles"

    @property
    def resumen(self):
        """S14, p. 22: filter descarta las partes vacías y join las une."""
        partes = [self.presentacion, self.sabor, f"«{self.dedicatoria}»" if self.dedicatoria else ""]
        return " · ".join(filter(None, partes))

    def __str__(self):
        return self.resumen


# ---------------------------------------------------------------- tortas personalizadas


class SolicitudPersonalizada(models.Model):
    """Pedido de una torta a medida: el cliente la diseña, el personal la cotiza."""

    class Ocasion(models.TextChoices):
        CUMPLEANOS = "cumpleanos", "Cumpleaños"
        BODA = "boda", "Boda"
        QUINCE = "quince", "Quinceañero"
        INFANTIL = "infantil", "Infantil o temática"
        BABY = "baby", "Baby shower"
        ANIVERSARIO = "aniversario", "Aniversario"
        CORPORATIVO = "corporativo", "Corporativo"
        OTRO = "otro", "Otra ocasión"

    class Estado(models.TextChoices):
        NUEVA = "nueva", "Recibida"
        COTIZADA = "cotizada", "Cotizada"
        ACEPTADA = "aceptada", "Aceptada"
        RECHAZADA = "rechazada", "No aceptada"

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="solicitudes"
    )
    nombre = models.CharField(max_length=100)
    telefono = models.CharField("teléfono / WhatsApp", max_length=20)
    correo = models.EmailField(blank=True)
    ocasion = models.CharField("ocasión", max_length=20, choices=Ocasion.choices)
    fecha_evento = models.DateField("fecha de entrega")
    tamano = models.CharField("tamaño", max_length=20)
    bizcocho = models.CharField(max_length=20)
    relleno = models.CharField(max_length=20)
    cobertura = models.CharField(max_length=20)
    extras = models.JSONField(default=list, blank=True)
    colores = models.CharField("colores o temática", max_length=120, blank=True)
    dedicatoria = models.CharField(max_length=60, blank=True)
    detalles = models.TextField("cuéntanos más", max_length=1000, blank=True)
    referencia = models.URLField("enlace a una foto de referencia", blank=True)
    precio_estimado = models.DecimalField(max_digits=10, decimal_places=2)
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.NUEVA)
    precio_cotizado = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(Decimal("0.01"))]
    )
    respuesta = models.TextField("respuesta de la pastelería", blank=True)
    creada = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creada", "-pk"]
        verbose_name = "solicitud de torta personalizada"
        verbose_name_plural = "solicitudes de tortas personalizadas"

    def __str__(self):
        return f"Solicitud {self.pk} · {self.get_ocasion_display()} · {self.nombre}"
