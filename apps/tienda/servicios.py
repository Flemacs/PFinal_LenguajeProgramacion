"""Transacciones de la tienda. Autor: Emerson Flores Calsina.

El servicio original del personal (apps/pedidos/servicios.py) exige is_staff y no se
modifica. Aquí se aplican las mismas reglas para el cliente: bloqueo ordenado de filas,
validación con las reglas Datalog existentes, precio histórico, token anti-duplicado y
reposición de stock una sola vez al cancelar.
"""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.catalogo.funciones import valor_stock
from apps.catalogo.models import Producto
from apps.pedidos.logica import inferir_disponibilidad
from apps.pedidos.models import Cliente, DetallePedido, Pedido
from apps.pedidos.servicios import estados_siguientes
from apps.usuarios.permisos import CLIENTE, rol_de
from apps.usuarios.servicios import cliente_de
from .funciones import (
    armar_boleta,
    descuento_promocional,
    normalizar_codigo,
    numero_boleta,
    tiempo_estimado,
    validar_pago,
)
from .carrito import Carrito
from .models import InfoPedido, OpcionDetalle, Presentacion, Promocion


def buscar_promocion(codigo):
    """Promoción vigente que corresponde al código, o None si no se escribió ninguno."""
    codigo = normalizar_codigo(codigo)
    if not codigo:
        return None
    promocion = Promocion.objects.filter(codigo=codigo).first()
    if promocion is None or not promocion.vigente():
        raise ValidationError("El código de promoción no existe o ya no está vigente.")
    return promocion


def _repetido(token, usuario, lineas):
    """Mismo token y mismo contenido: devuelve el pedido ya creado (doble clic o recarga)."""
    anterior = Pedido.objects.filter(token=token).first()
    if anterior is None:
        return None
    previo = sorted(anterior.detalles.values_list("producto_id", "cantidad"))
    if anterior.creado_por_id != usuario.pk or previo != sorted(lineas):
        raise ValidationError("Esta solicitud ya fue utilizada con otros datos.")
    return anterior


def _validar_lineas(lineas):
    if not lineas or len(lineas) > 20:
        raise ValidationError("Agregue entre 1 y 20 productos al carrito.")
    ids = [p for p, _ in lineas]  # S13, p. 21: lista de identificadores
    if len(set(ids)) != len(ids):
        raise ValidationError("No repita productos en el pedido.")
    if any(type(c) is not int or not 1 <= c <= 99 for _, c in lineas):
        raise ValidationError("Las cantidades deben ser enteros de 1 a 99.")
    return ids


@transaction.atomic
def registrar_pedido_cliente(
    *,
    usuario,
    lineas,
    token,
    metodo_pago,
    datos_pago=None,
    tipo_entrega=InfoPedido.TipoEntrega.DELIVERY,
    direccion="",
    distrito=None,
    codigo_promocion="",
    observaciones="",
    opciones=None,
):
    """CU01 Registrar Pedido: verifica stock y pago, crea el pedido y reserva las unidades."""
    if not usuario.is_authenticated or not usuario.is_active or rol_de(usuario) != CLIENTE:
        raise PermissionDenied
    ids = _validar_lineas(lineas)
    if tipo_entrega not in InfoPedido.TipoEntrega.values:
        raise ValidationError("Seleccione un tipo de entrega válido.")
    direccion = (direccion or "").strip()
    if tipo_entrega == InfoPedido.TipoEntrega.DELIVERY and not (direccion and distrito):
        raise ValidationError("Para delivery indique la dirección y el distrito.")

    cliente = cliente_de(usuario)
    Cliente.objects.select_for_update().get(pk=cliente.pk)
    anterior = _repetido(token, usuario, lineas)
    if anterior:
        return anterior

    # Bloqueos en orden de pk: evita interbloqueos entre compras simultáneas.
    productos = list(Producto.objects.select_for_update().filter(pk__in=ids).order_by("pk"))
    if len(productos) != len(ids):
        raise ValidationError("Algún producto ya no existe.")
    por_id = {p.pk: p for p in productos}
    for producto_id, cantidad in lineas:
        producto = por_id[producto_id]
        hechos = [{"id": producto.pk, "stock": producto.stock, "activo": producto.activo}]
        # Reutiliza la regla Datalog cubre(P, Q) del proyecto original.
        if producto.pk not in inferir_disponibilidad(hechos, cantidad)["cubren"]:
            raise ValidationError(f"{producto.nombre}: producto inactivo o stock insuficiente.")

    # Precio de cada línea: el del tamaño elegido o, si el producto no tiene tamaños, el del producto.
    elegidas = {}
    for producto_id, _ in lineas:
        datos = (opciones or {}).get(producto_id, {})
        presentacion_id, sabor, dedicatoria = Carrito.validar_opciones(
            por_id[producto_id], datos.get("presentacion"), datos.get("sabor", ""), datos.get("dedicatoria", "")
        )
        presentacion = Presentacion.objects.filter(pk=presentacion_id).first() if presentacion_id else None
        elegidas[producto_id] = (presentacion, sabor, dedicatoria)
    precio_de_linea = {
        p: (elegidas[p][0].precio if elegidas[p][0] else por_id[p].precio) for p, _ in lineas
    }
    promocion = buscar_promocion(codigo_promocion)
    bruto = valor_stock((precio_de_linea[p], c) for p, c in lineas)
    descuento = descuento_promocional(bruto, promocion.descuento) if promocion else 0
    pago = validar_pago(metodo_pago, datos_pago or {}, bruto - descuento)
    if not pago.valido:
        raise ValidationError(pago.mensaje)

    pedido = Pedido.objects.create(
        cliente=cliente, creado_por=usuario, observaciones=observaciones.strip(), token=token
    )
    InfoPedido.objects.create(
        pedido=pedido,
        metodo_pago=metodo_pago,
        referencia_pago=pago.referencia,
        tipo_entrega=tipo_entrega,
        direccion_entrega=direccion if tipo_entrega == InfoPedido.TipoEntrega.DELIVERY else "",
        distrito=distrito if tipo_entrega == InfoPedido.TipoEntrega.DELIVERY else None,
        promocion=promocion,
        descuento=descuento,
        vuelto=pago.vuelto,
        tiempo_estimado=tiempo_estimado(tipo_entrega, sum(c for _, c in lineas)),
    )
    for producto_id, cantidad in lineas:
        producto = por_id[producto_id]
        detalle = DetallePedido.objects.create(
            pedido=pedido, producto=producto, cantidad=cantidad, precio_unitario=precio_de_linea[producto_id]
        )
        presentacion, sabor, dedicatoria = elegidas[producto_id]
        if presentacion or sabor or dedicatoria:
            OpcionDetalle.objects.create(
                detalle=detalle,
                presentacion=presentacion.nombre if presentacion else "",
                porciones=presentacion.porciones if presentacion else "",
                sabor=sabor,
                dedicatoria=dedicatoria,
            )
        Producto.objects.filter(pk=producto_id).update(
            stock=F("stock") - cantidad, fecha_actualizacion=timezone.now()
        )
    return pedido


def reponer_stock(pedido):
    """Devuelve al stock las unidades del pedido; bloquea en el mismo orden que al registrar."""
    detalles = list(pedido.detalles.all())
    ids = [d.producto_id for d in detalles]
    list(Producto.objects.select_for_update().filter(pk__in=ids).order_by("pk"))
    for detalle in detalles:
        Producto.objects.filter(pk=detalle.producto_id).update(
            stock=F("stock") + detalle.cantidad, fecha_actualizacion=timezone.now()
        )


@transaction.atomic
def avanzar_pedido(pedido_id, nuevo_estado):
    """Cambia el estado respetando TRANSICIONES_ESTADO del proyecto original.

    Lo usan la tienda y las entregas (cliente y repartidor no son personal is_staff).
    Si el destino no es un paso directo, recorre los pasos intermedios válidos para que el
    historial registre cada uno (por ejemplo, confirmado → en preparación → entregado).
    """
    pedido = Pedido.objects.select_for_update().get(pk=pedido_id)
    camino = []
    actual = pedido.estado
    # S13, pp. 11-12: while con condición de parada; como máximo recorre todos los estados.
    while actual != nuevo_estado and len(camino) < len(Pedido.Estado.values):
        siguientes = estados_siguientes(actual)
        if nuevo_estado in siguientes:
            actual = nuevo_estado
        else:
            avance = [e for e in siguientes if e != Pedido.Estado.CANCELADO]
            if not avance:
                raise ValidationError("El cambio de estado no está permitido.")
            actual = avance[0]
        camino.append(actual)
    if nuevo_estado == Pedido.Estado.CANCELADO and camino:
        reponer_stock(pedido)
    for estado in camino:
        pedido.estado = estado
        pedido.save(update_fields=["estado"])  # cada guardado deja su fila en el historial
    return pedido


@transaction.atomic
def cancelar_pedido_cliente(*, usuario, pedido_id):
    """El cliente puede cancelar solo mientras su pedido sigue pendiente."""
    pedido = Pedido.objects.select_for_update().get(pk=pedido_id)
    if pedido.creado_por_id != usuario.pk:
        raise PermissionDenied
    if pedido.estado == Pedido.Estado.CANCELADO:
        return pedido
    if pedido.estado != Pedido.Estado.PENDIENTE:
        raise ValidationError("El pedido ya fue confirmado; comuníquese con la pastelería para cancelarlo.")
    return avanzar_pedido(pedido.pk, Pedido.Estado.CANCELADO)


def repetir_pedido(carrito, pedido):
    """CU03, paso 4: agrega al carrito los productos de un pedido anterior que sigan disponibles.

    Devuelve dos listas: los productos agregados y los mensajes de los que no se pudieron agregar.
    """
    agregados, omitidos = [], []
    for detalle in pedido.detalles.select_related("producto", "opcion"):
        try:
            opcion = getattr(detalle, "opcion", None)
            presentacion = None
            if opcion and opcion.presentacion:
                presentacion = (
                    Presentacion.objects.filter(ficha__producto_id=detalle.producto_id, nombre=opcion.presentacion)
                    .values_list("pk", flat=True)
                    .first()
                )
            carrito.agregar(
                detalle.producto_id,
                detalle.cantidad,
                presentacion=presentacion,
                sabor=opcion.sabor if opcion else "",
                dedicatoria=opcion.dedicatoria if opcion else "",
            )
        except ValidationError as error:
            omitidos.append(f"{detalle.producto.nombre}: {error.messages[0]}")
        else:
            agregados.append(detalle.producto)
    return agregados, omitidos


def boleta_de(pedido):
    """Boleta del pedido con los precios históricos de sus detalles y el descuento cobrado.

    Polimorfismo (S15, p. 28): armar_boleta solo usa `.subtotal`, así que acepta tanto
    LineaCarrito como DetallePedido; aquí se pasan los detalles con su precio histórico.
    """
    lineas = list(pedido.detalles.select_related("producto", "opcion"))
    info = getattr(pedido, "info", None)
    descuento = info.descuento if info is not None else 0
    return armar_boleta(numero_boleta(pedido.pk), lineas, descuento)
