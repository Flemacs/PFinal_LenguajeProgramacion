"""Programación funcional. Autor: Kevin Santiago Morales Zúñiga. Colaborador: Juan Velasquez."""

from decimal import Decimal


def valor_stock(registros):
    """Suma pares (precio Decimal, cantidad int) para existencias o detalles de pedidos."""
    # S14, pp. 19-20: función con argumentos y retorno; S13, p. 24: pares en tuplas.
    # Los importes se mantienen en Decimal; NumPy se reserva para cantidades enteras.
    return sum((precio * cantidad for precio, cantidad in registros), Decimal("0.00"))


def limpiar_busqueda(texto):
    """Quita espacios y bytes NUL: PostgreSQL rechaza NUL en texto y provocaba un error 500."""
    return (texto or "").replace("\x00", "").strip()
