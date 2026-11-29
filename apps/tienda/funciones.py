"""Programación funcional de la tienda. Autor: Emerson Flores Calsina.

Funciones puras: reciben datos y devuelven resultados sin consultar la base de datos ni
modificar sus argumentos, por eso se prueban sin PostgreSQL. Los importes usan Decimal.
"""

from collections import defaultdict, namedtuple
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from functools import reduce

IGV = Decimal("0.18")
# Datos de Yape de la pastelería que se muestran junto al QR (ficticios, de demostración).
YAPE_TITULAR = "Pastelería Mistianos"
YAPE_NUMERO = "951 470 286"

# Canales de atención (ficticios). S14, p. 16: diccionario de datos de la empresa.
CONTACTO = {
    "whatsapp": "51951470286",
    "whatsapp_visible": "+51 951 470 286",
    "telefono": "(054) 431 275",
    "correo": "pedidos@mistianos.com",
    "direccion": "Calle Mercaderes 214, Cercado de Arequipa",
    "horario": (("Lunes a viernes", "9:00 a 20:00"), ("Sábados", "9:00 a 21:00"), ("Domingos", "10:00 a 14:00")),
}

# ---------------------------------------------------------------- cotizador de tortas personalizadas
# S13, p. 24: tuplas (código, texto, precio). El precio de cada opción se suma al estimado.
TAMANOS = (
    ("16cm", "16 cm · 6 a 8 porciones", Decimal("70")),
    ("20cm", "20 cm · 12 a 15 porciones", Decimal("110")),
    ("24cm", "24 cm · 20 a 22 porciones", Decimal("160")),
    ("26cm", "26 cm · 25 a 28 porciones", Decimal("195")),
    ("long24", "Long cake 24 cm · 18 a 20 porciones", Decimal("180")),
    ("dos-pisos", "Dos pisos · 35 a 40 porciones", Decimal("320")),
)
BIZCOCHOS = (
    ("vainilla", "Vainilla", Decimal("0")),
    ("chocolate", "Chocolate", Decimal("0")),
    ("marmoleado", "Marmoleado", Decimal("0")),
    ("red-velvet", "Red velvet", Decimal("15")),
    ("zanahoria", "Zanahoria con nueces", Decimal("15")),
)
RELLENOS = (
    ("manjar", "Manjar blanco", Decimal("0")),
    ("fudge", "Fudge de chocolate", Decimal("0")),
    ("lucuma", "Crema de lúcuma", Decimal("10")),
    ("frutos-rojos", "Frutos rojos", Decimal("15")),
    ("maracuya", "Mousse de maracuyá", Decimal("12")),
)
COBERTURAS = (
    ("chantilly", "Crema chantilly", Decimal("0")),
    ("buttercream", "Buttercream", Decimal("20")),
    ("ganache", "Ganache de chocolate", Decimal("25")),
    ("fondant", "Fondant", Decimal("60")),
)
EXTRAS = (
    ("topper", "Topper personalizado", Decimal("25")),
    ("flores", "Flores naturales", Decimal("40")),
    ("foto", "Lámina comestible con foto", Decimal("20")),
    ("velas", "Velas y bengalas", Decimal("10")),
)
DIAS_ANTICIPACION = 3


def opciones(tabla):
    """Pares (código, texto) para los campos de selección de un formulario."""
    return [(codigo, texto) for codigo, texto, _ in tabla]


def precio_de(tabla, codigo):
    """S14, p. 22: next con una expresión generadora busca el precio del código."""
    return next((precio for c, _, precio in tabla if c == codigo), CERO)


def estimar_personalizada(tamano, bizcocho, relleno, cobertura, extras=()):
    """Precio referencial de una torta personalizada: suma del tamaño y de cada opción elegida."""
    base = precio_de(TAMANOS, tamano)
    adicionales = [precio_de(BIZCOCHOS, bizcocho), precio_de(RELLENOS, relleno), precio_de(COBERTURAS, cobertura)]
    adicionales += [precio_de(EXTRAS, extra) for extra in extras]
    return redondear(base + sum(adicionales, CERO))


def tabla_precios_json():
    """Mismas tablas para el cotizador en vivo del navegador (una sola fuente de precios)."""
    convertir = lambda tabla: {codigo: float(precio) for codigo, _, precio in tabla}
    return {
        "tamano": convertir(TAMANOS),
        "bizcocho": convertir(BIZCOCHOS),
        "relleno": convertir(RELLENOS),
        "cobertura": convertir(COBERTURAS),
        "extras": convertir(EXTRAS),
    }
CENTIMO = Decimal("0.01")
CERO = Decimal("0.00")

# S14, p. 13: tuplas nombradas; se accede por nombre o por índice sin definir una clase.
# Las opciones tienen valores por defecto: una línea sin tamaño ni sabor sigue siendo válida.
LineaCarrito = namedtuple(
    "LineaCarrito",
    "producto cantidad subtotal presentacion sabor dedicatoria precio",
    defaults=(None, "", "", None),
)
Boleta = namedtuple("Boleta", "numero lineas bruto descuento total subtotal igv")
ResultadoPago = namedtuple("ResultadoPago", "valido mensaje referencia vuelto")


def redondear(valor):
    """Redondea a céntimos de sol con la regla comercial (0.005 sube)."""
    return Decimal(valor).quantize(CENTIMO, rounding=ROUND_HALF_UP)


def subtotal_linea(precio, cantidad):
    return redondear(precio * cantidad)


def total_lineas(lineas):
    """S14, pp. 19 y 22: reduce con una función lambda acumula los subtotales."""
    return reduce(lambda acumulado, linea: acumulado + linea.subtotal, lineas, CERO)


def descuento_promocional(total, porcentaje):
    """Importe que descuenta una promoción expresada en porcentaje."""
    return redondear(Decimal(total) * Decimal(porcentaje) / Decimal(100))


def desglosar_igv(total_con_igv):
    """Separa la base imponible y el IGV de un precio que ya incluye impuesto."""
    subtotal = redondear(Decimal(total_con_igv) / (1 + IGV))
    return subtotal, redondear(Decimal(total_con_igv) - subtotal)


def normalizar_codigo(texto):
    """S12, pp. 15 y 18: split/join quitan espacios y upper unifica (verano 10 -> VERANO10)."""
    return "".join((texto or "").split()).upper()


def numero_boleta(pedido_id, serie="B001"):
    """Número de boleta: serie y correlativo de seis dígitos (formato de cadena, S11, p. 23)."""
    return f"{serie}-{pedido_id:06d}"


def armar_boleta(numero, lineas, descuento=CERO):
    """Calcula los importes de la boleta a partir de sus líneas y del descuento cobrado."""
    lineas = tuple(lineas)  # S13, p. 24: la boleta no debe alterarse después de emitida.
    bruto = total_lineas(lineas)
    descuento = min(redondear(descuento), bruto)
    total = bruto - descuento
    subtotal, igv = desglosar_igv(total)
    return Boleta(numero, lineas, bruto, descuento, total, subtotal, igv)


def unidades_por_producto(pares):
    """S14, p. 16: defaultdict suma las cantidades de productos repetidos."""
    acumulado = defaultdict(int)
    for producto, cantidad in pares:
        acumulado[producto] += cantidad
    return dict(acumulado)


def solo_digitos(texto):
    """S14, p. 22: filter con lambda conserva únicamente los dígitos."""
    return "".join(filter(lambda c: c.isdigit(), texto or ""))


def luhn_valido(numero):
    """Algoritmo de Luhn que usan las tarjetas: detecta errores de digitación.

    S13, pp. 16-18: enumerate recorre los dígitos invertidos con su posición; los de
    posición impar se duplican y, si pasan de 9, se les resta 9.
    """
    digitos = [int(c) for c in reversed(solo_digitos(numero))]
    if not 13 <= len(digitos) <= 19:
        return False
    total = sum(d if i % 2 == 0 else (d * 2 - 9 if d * 2 > 9 else d * 2) for i, d in enumerate(digitos))
    return total % 10 == 0


def vencimiento_valido(texto, hoy=None):
    """Acepta MM/AA y comprueba que la tarjeta no haya vencido."""
    hoy = hoy or date.today()
    partes = (texto or "").strip().split("/")
    if len(partes) != 2 or not all(p.isdigit() and len(p) == 2 for p in partes):
        return False
    mes, anio = int(partes[0]), 2000 + int(partes[1])
    return 1 <= mes <= 12 and (anio, mes) >= (hoy.year, hoy.month)


def celular_valido(texto):
    """Celular peruano para Yape: 9 dígitos que empiezan con 9."""
    digitos = solo_digitos(texto)
    return len(digitos) == 9 and digitos.startswith("9")


def enmascarar(texto, visibles=4):
    """Guarda solo los últimos dígitos de la tarjeta o del celular (S12, p. 11: slicing)."""
    digitos = solo_digitos(texto)
    return "•" * max(len(digitos) - visibles, 0) + digitos[-visibles:]


def validar_pago(metodo, datos, total, hoy=None):
    """CU01, pasos 5-6: valida el método de pago elegido; no cobra ni guarda datos sensibles.

    S12, pp. 23-24: match/case selecciona la regla de cada método y `_` atrapa el resto.
    """
    total = Decimal(total)
    match metodo:
        case "tarjeta":
            if not luhn_valido(datos.get("numero_tarjeta", "")):
                return ResultadoPago(False, "El número de tarjeta no es válido.", "", CERO)
            if not vencimiento_valido(datos.get("vencimiento", ""), hoy):
                return ResultadoPago(False, "La tarjeta está vencida o la fecha no tiene el formato MM/AA.", "", CERO)
            cvv = solo_digitos(datos.get("cvv", ""))
            if len(cvv) not in (3, 4):
                return ResultadoPago(False, "El código de seguridad tiene 3 o 4 dígitos.", "", CERO)
            return ResultadoPago(True, "", "Tarjeta " + enmascarar(datos["numero_tarjeta"]), CERO)
        case "yape":
            # El cliente escanea el QR de la pastelería y escribe el número de operación del pago.
            if not celular_valido(datos.get("celular", "")):
                return ResultadoPago(False, "Ingrese el celular de 9 dígitos con el que pagó por Yape.", "", CERO)
            operacion = solo_digitos(datos.get("operacion", ""))
            if not 6 <= len(operacion) <= 12:
                return ResultadoPago(False, "Ingrese el número de operación que muestra Yape después de pagar.", "", CERO)
            return ResultadoPago(True, "", f"Yape {enmascarar(datos['celular'], 3)} · op. {operacion}", CERO)
        case "efectivo":
            paga_con = datos.get("paga_con")
            if paga_con in (None, ""):
                return ResultadoPago(True, "", "Efectivo (monto exacto)", CERO)
            paga_con = Decimal(paga_con)
            if paga_con < total:
                return ResultadoPago(False, f"El monto en efectivo debe cubrir el total de S/ {total:.2f}.", "", CERO)
            return ResultadoPago(True, "", f"Efectivo, paga con S/ {paga_con:.2f}", redondear(paga_con - total))
        case _:
            return ResultadoPago(False, "Seleccione un método de pago válido.", "", CERO)


def tiempo_estimado(tipo_entrega, unidades):
    """Minutos estimados que se informan al confirmar el pedido (CU01, paso 8).

    Recojo: 30 minutos de preparación. Delivery: 45 minutos más 5 por cada unidad
    adicional, con un máximo de 120. min() y max() acotan el resultado.
    """
    if tipo_entrega == "recojo":
        return 30
    return min(45 + 5 * max(unidades - 1, 0), 120)
