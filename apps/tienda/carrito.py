"""Carrito de compras guardado en la sesión. Autor: Emerson Flores Calsina.

El carrito es un diccionario dentro de la sesión; no ocupa tablas ni reserva stock:
    {id de producto: {"c": cantidad, "p": id de presentación, "s": sabor, "d": dedicatoria}}
Un producto ocupa una sola línea (el detalle de pedido original no admite repetirlo), así
que elegir otro tamaño o sabor del mismo producto reemplaza esa línea. El stock se valida
y se reserva recién al confirmar el pedido.
"""

from django.core.exceptions import ValidationError

from apps.catalogo.models import Producto
from .funciones import LineaCarrito, subtotal_linea, total_lineas
from .models import Presentacion


# S15, pp. 14-18: clase con constructor, atributo protegido, propiedades y métodos.
class Carrito:
    CLAVE = "carrito"
    MAX_LINEAS = 20  # mismo límite que el registro de pedidos del personal
    MAX_CANTIDAD = 99

    def __init__(self, request):
        self.sesion = request.session
        # S14, p. 16: diccionario por comprensión; acepta también el formato antiguo {id: cantidad}.
        self._datos = {str(k): self._normalizar(v) for k, v in self.sesion.get(self.CLAVE, {}).items()}

    @staticmethod
    def _normalizar(valor):
        if isinstance(valor, dict):
            return {"c": int(valor.get("c", 1)), "p": valor.get("p"), "s": valor.get("s", ""), "d": valor.get("d", "")}
        return {"c": int(valor), "p": None, "s": "", "d": ""}

    @staticmethod
    def validar_cantidad(valor):
        """S15, p. 17: método estático; convierte y valida una cantidad entera de 1 a 99."""
        try:
            cantidad = int(str(valor).strip())
        except (TypeError, ValueError):
            raise ValidationError("La cantidad debe ser un número entero.") from None
        if not 1 <= cantidad <= Carrito.MAX_CANTIDAD:
            raise ValidationError(f"La cantidad debe estar entre 1 y {Carrito.MAX_CANTIDAD}.")
        return cantidad

    def _guardar(self):
        self.sesion[self.CLAVE] = self._datos
        self.sesion.modified = True

    @staticmethod
    def validar_opciones(producto, presentacion_id=None, sabor="", dedicatoria=""):
        """Comprueba que el tamaño y el sabor pertenezcan al producto. Devuelve los valores limpios."""
        ficha = getattr(producto, "ficha", None)
        presentacion = None
        if ficha is not None and ficha.presentaciones.exists():
            if not presentacion_id:
                raise ValidationError(f"Elige un tamaño para {producto.nombre}.")
            presentacion = ficha.presentaciones.filter(pk=presentacion_id).first()
            if presentacion is None:
                raise ValidationError("El tamaño elegido no corresponde a este producto.")
        sabor = (sabor or "").strip()
        if ficha is not None and ficha.sabores.exists():
            if sabor and not ficha.sabores.filter(nombre=sabor).exists():
                raise ValidationError("El sabor elegido no corresponde a este producto.")
            sabor = sabor or ficha.sabores.first().nombre
        else:
            sabor = ""
        dedicatoria = " ".join((dedicatoria or "").split())[:60]
        return (presentacion.pk if presentacion else None), sabor, dedicatoria

    def agregar(self, producto_id, cantidad=1, reemplazar=False, *, presentacion=None, sabor="", dedicatoria=""):
        """Suma (o reemplaza) un producto activo sin superar su stock.

        Si llegan otras opciones para un producto que ya está en el carrito, la línea se
        reemplaza con las nuevas opciones y la cantidad indicada.
        """
        cantidad = self.validar_cantidad(cantidad)
        producto = Producto.objects.select_related("ficha").filter(pk=producto_id, activo=True).first()
        if producto is None:
            raise ValidationError("El producto ya no está disponible.")
        clave = str(producto.pk)
        actual = self._datos.get(clave)
        if reemplazar and actual and presentacion is None and not sabor:
            # Solo se cambia la cantidad desde el carrito: se conservan las opciones elegidas.
            presentacion, sabor, dedicatoria = actual["p"], actual["s"], actual["d"]
        presentacion, sabor, dedicatoria = self.validar_opciones(producto, presentacion, sabor, dedicatoria)
        mismas = actual is not None and (actual["p"], actual["s"], actual["d"]) == (presentacion, sabor, dedicatoria)
        nueva = actual["c"] + cantidad if (mismas and not reemplazar) else cantidad
        if nueva > producto.stock:
            raise ValidationError(
                f"Solo quedan {producto.stock} unidades de {producto.nombre}."
                if producto.stock
                else f"{producto.nombre} está agotado."
            )
        if nueva > self.MAX_CANTIDAD:
            raise ValidationError(f"Máximo {self.MAX_CANTIDAD} unidades por producto.")
        if clave not in self._datos and len(self._datos) >= self.MAX_LINEAS:
            raise ValidationError(f"El carrito admite hasta {self.MAX_LINEAS} productos distintos.")
        self._datos[clave] = {"c": nueva, "p": presentacion, "s": sabor, "d": dedicatoria}
        self._guardar()
        return producto

    def quitar(self, producto_id):
        self._datos.pop(str(producto_id), None)
        self._guardar()

    def vaciar(self):
        self._datos = {}
        self._guardar()

    def __len__(self):
        """Unidades totales (el número del encabezado); no consulta la base de datos."""
        return sum(item["c"] for item in self._datos.values())

    def __bool__(self):
        return bool(self._datos)

    def __iter__(self):
        """S14, p. 24: generador; produce una LineaCarrito por cada producto activo."""
        productos = Producto.objects.select_related("categoria").filter(
            pk__in=[int(k) for k in self._datos], activo=True
        )
        ids_presentacion = [item["p"] for item in self._datos.values() if item["p"]]
        presentaciones = Presentacion.objects.in_bulk(ids_presentacion)
        for producto in productos.order_by("nombre", "pk"):
            item = self._datos[str(producto.pk)]
            presentacion = presentaciones.get(item["p"])
            precio = presentacion.precio if presentacion else producto.precio
            yield LineaCarrito(
                producto, item["c"], subtotal_linea(precio, item["c"]), presentacion, item["s"], item["d"], precio
            )

    def lineas(self):
        return list(self)

    @property
    def total(self):
        return total_lineas(self)

    def problemas(self):
        """CU01, paso 6: productos retirados o con stock insuficiente antes de confirmar."""
        productos = Producto.objects.in_bulk([int(k) for k in self._datos])
        resultado = []
        for clave, item in self._datos.items():
            producto = productos.get(int(clave))
            if producto is None or not producto.activo:
                resultado.append((producto, clave, "Ya no está a la venta."))
            elif item["c"] > producto.stock:
                texto = f"Solo quedan {producto.stock} unidades." if producto.stock else "Está agotado."
                resultado.append((producto, clave, texto))
        return resultado

    def pares(self):
        """Pares (id, cantidad) ordenados, como los recibe el servicio de pedidos."""
        return sorted((int(k), item["c"]) for k, item in self._datos.items())

    def opciones(self):
        """{id de producto: {"presentacion", "sabor", "dedicatoria"}} para el servicio de pedidos."""
        return {
            int(k): {"presentacion": item["p"], "sabor": item["s"], "dedicatoria": item["d"]}
            for k, item in self._datos.items()
        }
