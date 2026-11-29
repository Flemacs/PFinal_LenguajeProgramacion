"""Fotos de los productos, ampliada para el catálogo nuevo. Autor: Emerson Flores Calsina.

Tiene el mismo nombre que la biblioteca original (apps/catalogo/templatetags/catalogo_imagenes.py).
Como la tienda está después del catálogo en INSTALLED_APPS, Django usa esta versión en todas
las plantillas, también en las originales, sin modificar el archivo original:
1. Los 8 productos originales conservan su foto exacta (se reutiliza el diccionario original).
2. Los demás reciben la foto más parecida según palabras de su nombre o su categoría,
   en lugar de repetir siempre la foto de portada.
"""

from django import template
from django.utils.text import slugify

from apps.catalogo.templatetags.catalogo_imagenes import FOTOGRAFIAS

register = template.Library()

# S13, p. 24: tuplas (palabras clave, foto, descripción). Se revisan en orden: gana la primera.
POR_PALABRA = (
    (("chocoteja", "trufa"), "brownie", "Bombones de chocolate"),
    (("chocolate", "selva-negra", "cacao", "red-velvet"), "torta-chocolate", "Torta de chocolate"),
    (("fresa", "frutos", "frambuesa", "helada", "frutilla"), "torta-frutos-rojos", "Torta con frutos rojos"),
    (("vainilla", "lucuma", "zanahoria", "novia", "pionono", "keke", "naranja", "manjar"), "torta-vainilla", "Torta de vainilla con crema"),
    (("cheesecake", "pie", "limon", "maracuya", "manzana"), "cheesecake", "Postre individual con cobertura de frutas"),
    (("tres-leches", "suspiro", "queso-helado", "arroz", "mazamorra"), "tres-leches", "Postre de leche con crema"),
    (("brownie", "galleta", "avena"), "brownie", "Brownies de chocolate"),
    (("alfajor", "empanada", "bomba", "bocadito-de-manjar"), "alfajores", "Alfajores y bocaditos"),
    (("tartaleta", "bocadito", "mini"), "tartaleta", "Tartaletas pequeñas con crema y fruta"),
)
POR_CATEGORIA = {
    "tortas": ("torta-vainilla", "Torta de la casa"),
    "postres": ("cheesecake", "Postre de la casa"),
    "bocaditos": ("tartaleta", "Bocaditos surtidos"),
}


def elegir_foto(nombre, categoria=""):
    """Función pura: devuelve (archivo, descripción) para un producto."""
    clave = slugify(nombre)
    if clave in FOTOGRAFIAS:
        return FOTOGRAFIAS[clave]
    for palabras, archivo, descripcion in POR_PALABRA:
        # S11, p. 21: any con una expresión generadora; basta una coincidencia.
        if any(p in clave for p in palabras):
            return archivo, f"{descripcion}; imagen referencial"
    return POR_CATEGORIA.get(
        slugify(categoria), ("portada-pasteleria", "Selección de torta, alfajores y postres; imagen referencial")
    )


@register.simple_tag
def imagen_producto(producto):
    """Misma interfaz que la etiqueta original: {% imagen_producto producto as imagen %}."""
    if producto is None:
        archivo, descripcion = "portada-pasteleria", "Selección de la pastelería"
    else:
        categoria = getattr(getattr(producto, "categoria", None), "nombre", "")
        archivo, descripcion = elegir_foto(producto.nombre, categoria)
    return {"ruta": f"img/pasteleria/{archivo}.jpg", "alt": descripcion}
