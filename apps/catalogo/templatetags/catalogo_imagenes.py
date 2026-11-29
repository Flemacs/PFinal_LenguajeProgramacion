"""Imágenes locales del catálogo. Autor: Kevin Santiago Morales Zúñiga."""

from django import template
from django.utils.text import slugify

register = template.Library()

# S14, p. 16: diccionario que relaciona nombres con recursos de presentación.
# Las fotografías son ilustrativas; no agregan columnas a la base de datos.
FOTOGRAFIAS = {
    "torta-de-chocolate": ("torta-chocolate", "Torta de chocolate con ganache y una porción cortada"),
    "torta-de-vainilla": ("torta-vainilla", "Torta de vainilla con cobertura de crema"),
    "torta-de-frutos-rojos": ("torta-frutos-rojos", "Torta con fresas, frambuesas y arándanos"),
    "cheesecake-individual": ("cheesecake", "Cheesecake individual con cobertura de frutos rojos"),
    "brownie-artesanal": ("brownie", "Brownies de chocolate de textura húmeda"),
    "tres-leches": ("tres-leches", "Porción de tres leches con crema y fresa"),
    "alfajores-de-la-casa": ("alfajores", "Alfajores rellenos de manjar y espolvoreados con azúcar"),
    "mini-tartaleta": ("tartaleta", "Tartaletas pequeñas con crema y frutas frescas"),
}


@register.simple_tag
def imagen_producto(producto):
    """Selecciona la foto por nombre; otros productos usan la selección general."""
    archivo, descripcion = FOTOGRAFIAS.get(
        slugify(producto.nombre),
        ("portada-pasteleria", "Selección de torta, alfajores y postres; imagen referencial"),
    )
    return {"ruta": f"img/pasteleria/{archivo}.jpg", "alt": descripcion}
