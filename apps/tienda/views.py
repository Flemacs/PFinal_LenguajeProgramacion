"""Páginas de la tienda en línea. Autor: Emerson Flores Calsina."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.db.models import Count, Q, Sum
from django.db.models.deletion import ProtectedError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods

from apps.catalogo.funciones import limpiar_busqueda
from apps.catalogo.models import Categoria, Producto
from apps.entregas.models import Entrega
from apps.pedidos.models import DetallePedido, Pedido
from apps.usuarios.models import Distrito
from apps.usuarios.permisos import administrador_required, cliente_required, personal_rol_required
from .carrito import Carrito
from apps.usuarios.servicios import usuarios_con_rol
from .forms import (
    CheckoutForm,
    ContactoForm,
    CotizacionForm,
    FichaProductoForm,
    PresentacionesFormSet,
    PromocionForm,
    SaboresFormSet,
    SolicitudPersonalizadaForm,
)
from .funciones import (
    BIZCOCHOS,
    COBERTURAS,
    CONTACTO,
    EXTRAS,
    RELLENOS,
    TAMANOS,
    YAPE_NUMERO,
    YAPE_TITULAR,
    descuento_promocional,
    estimar_personalizada,
    opciones,
    tabla_precios_json,
)
from .logica import sugerir_alternativas
from .models import FichaProducto, MensajeContacto, Promocion, SolicitudPersonalizada
from .notificaciones import notificar
from .servicios import (
    boleta_de,
    buscar_promocion,
    cancelar_pedido_cliente,
    registrar_pedido_cliente,
    repetir_pedido,
)

ESTADOS_ACTIVOS = (
    Pedido.Estado.PENDIENTE,
    Pedido.Estado.CONFIRMADO,
    Pedido.Estado.EN_PREPARACION,
)


def _volver(request, por_defecto):
    """Redirige solo a direcciones del mismo sitio (evita redirecciones abiertas)."""
    destino = request.POST.get("siguiente") or request.GET.get("siguiente")
    if destino and url_has_allowed_host_and_scheme(destino, {request.get_host()}, request.is_secure()):
        return redirect(destino)
    return redirect(por_defecto)


# ---------------------------------------------------------------- páginas públicas


def _destacados(limite=6):
    """Productos activos más vendidos (sin pedidos cancelados); si faltan, se completan."""
    vendidos = (
        DetallePedido.objects.exclude(pedido__estado=Pedido.Estado.CANCELADO)
        .filter(producto__activo=True, producto__stock__gt=0)
        .values("producto")
        .annotate(unidades=Sum("cantidad"))
        .order_by("-unidades")[:limite]
    )
    ids = [v["producto"] for v in vendidos]
    productos = Producto.objects.select_related("categoria").in_bulk(ids)
    # S14, p. 10: lista por comprensión que respeta el orden de ventas.
    lista = [productos[i] for i in ids if i in productos]
    if len(lista) < limite:
        lista += list(
            Producto.objects.select_related("categoria")
            .filter(activo=True, stock__gt=0)
            .exclude(pk__in=ids)[: limite - len(lista)]
        )
    return lista


@require_http_methods(["GET"])
def inicio(request):
    """Página principal en formato landing: portada, servicio, categorías, pasos y promoción."""
    categorias = []
    for categoria in Categoria.objects.annotate(
        activos=Count("productos", filter=Q(productos__activo=True))
    ).filter(activos__gt=0):
        muestra = categoria.productos.filter(activo=True).order_by("-stock", "nombre").first()
        categorias.append({"categoria": categoria, "cantidad": categoria.activos, "muestra": muestra})
    vigentes = [p for p in Promocion.objects.filter(activa=True) if p.vigente()]
    # La de bienvenida va primero; si no está vigente, la de mayor descuento.
    promocion = min(vigentes, key=lambda p: (p.codigo != "BIENVENIDA10", -p.descuento), default=None)
    duraciones = [
        e.duracion_minutos
        for e in Entrega.objects.filter(estado=Entrega.Estado.ENTREGADA).order_by("-fecha_llegada")[:100]
        if e.duracion_minutos is not None
    ]
    return render(
        request,
        "tienda/inicio.html",
        {
            "destacados": _destacados(),
            "categorias": categorias[:3],
            "promocion": promocion,
            "distritos": Distrito.objects.all(),
            "entrega_promedio": round(sum(duraciones) / len(duraciones)) if duraciones else None,
        },
    )



@require_http_methods(["GET"])
def nosotros(request):
    """Página «Sobre nosotros» de la guía (4.6.1.4)."""
    return render(request, "tienda/nosotros.html")


def _productos_filtrados(request):
    productos = (
        Producto.objects.select_related("categoria", "ficha")
        .prefetch_related("ficha__presentaciones")
        .filter(activo=True)
    )
    q = limpiar_busqueda(request.GET.get("q", ""))
    categoria = limpiar_busqueda(request.GET.get("categoria", ""))
    if q:
        productos = productos.filter(
            Q(nombre__icontains=q) | Q(descripcion__icontains=q) | Q(categoria__nombre__icontains=q)
        )
    if categoria.isdecimal() and len(categoria) < 19:
        productos = productos.filter(categoria_id=int(categoria))
    filtros = request.GET.copy()
    filtros.pop("page", None)
    return productos, q, categoria, filtros.urlencode()


@require_http_methods(["GET"])
def tienda(request):
    """Página de la tienda (4.6.1.5): buscador, cantidad y botón Comprar."""
    productos, q, categoria, filtros = _productos_filtrados(request)
    return render(
        request,
        "tienda/tienda.html",
        {
            "page_obj": Paginator(productos, 9).get_page(request.GET.get("page")),
            "categorias": Categoria.objects.all(),
            "q": q,
            "categoria": categoria,
            "filtros": filtros,
            "modo": "tienda",
        },
    )


@require_http_methods(["GET"])
def productos(request):
    """La guía separa «Tienda» y «Productos»; aquí son una sola página: se redirige a la tienda."""
    destino = reverse("tienda:tienda")
    return redirect(f"{destino}?{request.GET.urlencode()}" if request.GET else destino)


@require_http_methods(["GET"])
def producto_detalle(request, pk):
    """Ficha del producto: tamaños con su precio, sabores, porciones e ingredientes."""
    producto = get_object_or_404(
        Producto.objects.select_related("categoria", "ficha").prefetch_related("ficha__presentaciones", "ficha__sabores"),
        pk=pk,
        activo=True,
    )
    ficha = getattr(producto, "ficha", None)
    presentaciones = list(ficha.presentaciones.all()) if ficha else []
    relacionados = (
        Producto.objects.select_related("categoria")
        .filter(activo=True, stock__gt=0, categoria=producto.categoria)
        .exclude(pk=producto.pk)
        .order_by("?")[:3]
    )
    return render(
        request,
        "tienda/producto.html",
        {
            "producto": producto,
            "ficha": ficha,
            "presentaciones": presentaciones,
            "sabores": list(ficha.sabores.all()) if ficha else [],
            # Precio y texto de cada tamaño para actualizar la ficha sin recargar.
            "precios": {
                str(p.pk): {"precio": float(p.precio), "texto": f"{p.nombre} ({p.porciones})" if p.porciones else p.nombre}
                for p in presentaciones
            },
            "relacionados": relacionados,
        },
    )


@require_http_methods(["GET", "POST"])
def contacto(request):
    """Página de contacto (4.6.1.7): guarda la consulta para el personal."""
    inicial = {}
    if request.user.is_authenticated:
        inicial = {"nombre": request.user.get_full_name(), "correo": request.user.email}
    form = ContactoForm(request.POST if request.method == "POST" else None, initial=inicial)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Gracias por escribirnos. Te responderemos en menos de 24 horas.")
        return redirect("tienda:contacto")
    return render(request, "tienda/contacto.html", {"form": form, "contacto": CONTACTO, "preguntas": PREGUNTAS})


# ---------------------------------------------------------------- carrito


@require_http_methods(["POST"])
def carrito_agregar(request):
    carrito = Carrito(request)
    try:
        producto = carrito.agregar(
            request.POST.get("producto"),
            request.POST.get("cantidad", 1),
            presentacion=request.POST.get("presentacion") or None,
            sabor=request.POST.get("sabor", ""),
            dedicatoria=request.POST.get("dedicatoria", ""),
        )
    except (ValidationError, ValueError) as error:
        mensaje = error.messages[0] if isinstance(error, ValidationError) else "Producto no válido."
        messages.error(request, mensaje)
        # Si falta elegir el tamaño, se lleva al cliente a la ficha del producto.
        if mensaje.startswith("Elige un tamaño") and str(request.POST.get("producto", "")).isdecimal():
            return redirect("tienda:producto", pk=int(request.POST["producto"]))
        return _volver(request, "tienda:tienda")
    messages.success(request, f"{producto.nombre} se agregó al carrito.")
    if request.POST.get("comprar"):
        return redirect("tienda:carrito")
    return _volver(request, "tienda:tienda")


@require_http_methods(["POST"])
def carrito_actualizar(request):
    try:
        Carrito(request).agregar(
            request.POST.get("producto"), request.POST.get("cantidad"), reemplazar=True
        )
    except (ValidationError, ValueError) as error:
        messages.error(request, error.messages[0] if isinstance(error, ValidationError) else "Producto no válido.")
    return redirect("tienda:carrito")


@require_http_methods(["POST"])
def carrito_quitar(request):
    Carrito(request).quitar(request.POST.get("producto", ""))
    messages.success(request, "Producto retirado del carrito.")
    return redirect("tienda:carrito")


def _problemas_con_alternativas(carrito):
    """Une los problemas del carrito con las alternativas que deduce Datalog (CU01, paso 2)."""
    problemas = carrito.problemas()
    if not problemas:
        return []
    registros = [
        {"id": p.pk, "activo": p.activo, "stock": p.stock, "categoria": p.categoria_id}
        for p in Producto.objects.only("pk", "activo", "stock", "categoria_id")
    ]
    resultado = []
    for producto, clave, texto in problemas:
        ids = sugerir_alternativas(registros, producto.pk) if producto else []
        alternativas = list(Producto.objects.filter(pk__in=ids).order_by("nombre"))
        resultado.append({"producto": producto, "clave": clave, "texto": texto, "alternativas": alternativas})
    return resultado


@require_http_methods(["GET"])
def carrito(request):
    """CU01, paso 4: revisar los productos seleccionados y el total."""
    carrito = Carrito(request)
    return render(
        request,
        "tienda/carrito.html",
        {
            "lineas": carrito.lineas(),
            "total": carrito.total,
            "problemas": _problemas_con_alternativas(carrito),
        },
    )


# ---------------------------------------------------------------- pedido del cliente


@cliente_required
@require_http_methods(["GET", "POST"])
def checkout(request):
    """CU01, pasos 3 a 8: entrega, pago, verificación y registro del pedido."""
    carrito = Carrito(request)
    if not carrito:
        messages.info(request, "Tu carrito está vacío. Elige tus productos en la tienda.")
        return redirect("tienda:tienda")
    if carrito.problemas():
        messages.error(request, "Revisa tu carrito: hay productos sin stock suficiente.")
        return redirect("tienda:carrito")

    perfil = getattr(request.user, "perfil", None)
    inicial = {}
    if perfil is not None:
        inicial["distrito"] = perfil.distrito_id
        if perfil.cliente_id:
            inicial["direccion"] = perfil.cliente.direccion
    form = CheckoutForm(request.POST if request.method == "POST" else None, initial=inicial)
    lineas = carrito.lineas()
    total = carrito.total
    descuento, promocion = 0, None

    if request.method == "POST" and form.is_valid():
        datos = form.cleaned_data
        try:
            promocion = buscar_promocion(datos["codigo_promocion"])
        except ValidationError as error:
            form.add_error("codigo_promocion", error)
        else:
            descuento = descuento_promocional(total, promocion.descuento) if promocion else 0
        if request.POST.get("accion") == "confirmar" and not form.errors:
            try:
                pedido = registrar_pedido_cliente(
                    usuario=request.user,
                    lineas=carrito.pares(),
                    opciones=carrito.opciones(),
                    token=datos["token"],
                    metodo_pago=datos["metodo_pago"],
                    datos_pago=form.datos_pago(),
                    tipo_entrega=datos["tipo_entrega"],
                    direccion=datos["direccion"],
                    distrito=datos["distrito"],
                    codigo_promocion=datos["codigo_promocion"],
                    observaciones=datos["observaciones"],
                )
            except ValidationError as error:
                form.add_error(None, error)
            except IntegrityError:
                form.add_error(None, "No se pudo registrar el pedido. Actualice la página e intente de nuevo.")
            else:
                carrito.vaciar()
                messages.success(request, f"¡Pedido {pedido.pk} registrado! Te avisaremos de cada cambio.")
                return redirect("tienda:pedido", pk=pedido.pk)
        elif request.POST.get("accion") == "aplicar" and promocion:
            messages.success(request, f"Código {promocion.codigo} aplicado: {promocion.descuento} % de descuento.")
    return render(
        request,
        "tienda/checkout.html",
        {
            "form": form,
            "lineas": lineas,
            "total": total,
            "descuento": descuento,
            "promocion": promocion,
            "a_pagar": total - descuento,
            "yape_titular": YAPE_TITULAR,
            "yape_numero": YAPE_NUMERO,
        },
    )


def _pedidos_del_cliente(usuario):
    return (
        Pedido.objects.filter(creado_por=usuario)
        .select_related("info")
        .prefetch_related("detalles__producto", "detalles__opcion")
    )


@cliente_required
@require_http_methods(["GET"])
def mis_pedidos(request):
    """CU03 Ver Historial de Pedidos (y punto de entrada de CU02)."""
    vista = request.GET.get("ver", "todos")
    datos = _pedidos_del_cliente(request.user)
    if vista == "activos":
        datos = datos.filter(estado__in=ESTADOS_ACTIVOS)
    else:
        vista = "todos"
    return render(
        request,
        "tienda/mis_pedidos.html",
        {
            "page_obj": Paginator(datos, 10).get_page(request.GET.get("page")),
            "vista": vista,
            "filtros": f"ver={vista}",
            "solicitudes": request.user.solicitudes.all()[:10],
        },
    )


def _pedido_propio(request, pk):
    pedido = get_object_or_404(_pedidos_del_cliente(request.user), pk=pk)
    return pedido


@cliente_required
@require_http_methods(["GET"])
def pedido(request, pk):
    """CU02: estado actual, historial de estados, entrega y boleta del pedido."""
    pedido = _pedido_propio(request, pk)
    return render(
        request,
        "tienda/pedido.html",
        {
            "pedido": pedido,
            "info": getattr(pedido, "info", None),
            "boleta": boleta_de(pedido),
            "historial": pedido.historial.all(),
            "entrega": getattr(pedido, "entrega", None),
            "puede_cancelar": pedido.estado == Pedido.Estado.PENDIENTE,
            "activo": pedido.estado in ESTADOS_ACTIVOS,
        },
    )


@cliente_required
@require_http_methods(["GET"])
def pedido_estado(request, pk):
    """CU02, paso 4: la página consulta este JSON para actualizar el estado sin recargar."""
    pedido = _pedido_propio(request, pk)
    entrega = getattr(pedido, "entrega", None)
    return JsonResponse(
        {
            "estado": pedido.estado,
            "estado_display": pedido.get_estado_display(),
            "entrega": entrega.get_estado_display() if entrega else "",
            # La firma cambia si hay un nuevo estado del pedido o de su entrega.
            "firma": f"{pedido.historial.count()}|{entrega.estado if entrega else ''}",
        }
    )


@cliente_required
@require_http_methods(["POST"])
def pedido_cancelar(request, pk):
    pedido = _pedido_propio(request, pk)
    try:
        cancelar_pedido_cliente(usuario=request.user, pedido_id=pedido.pk)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    except PermissionDenied:
        raise
    else:
        messages.success(request, "Pedido cancelado. Las unidades volvieron al stock.")
    return redirect("tienda:pedido", pk=pk)


@cliente_required
@require_http_methods(["POST"])
def pedido_repetir(request, pk):
    """CU03, flujo alternativo del paso 4: agrega los mismos productos y va al pago."""
    pedido = _pedido_propio(request, pk)
    agregados, omitidos = repetir_pedido(Carrito(request), pedido)
    for texto in omitidos:
        messages.error(request, texto)
    if not agregados:
        messages.error(request, "Ninguno de los productos de ese pedido está disponible ahora.")
        return redirect("tienda:pedido", pk=pk)
    messages.success(request, f"Se agregaron {len(agregados)} productos de tu pedido {pedido.pk}.")
    return redirect("tienda:checkout")


@cliente_required
@require_http_methods(["GET"])
def boleta(request, pk):
    """Boleta imprimible (el navegador permite guardarla como PDF)."""
    pedido = _pedido_propio(request, pk)
    return render(
        request,
        "tienda/boleta.html",
        {"pedido": pedido, "info": getattr(pedido, "info", None), "boleta": boleta_de(pedido)},
    )


# ---------------------------------------------------------------- notificaciones


@login_required(login_url="usuarios:ingresar")
@require_http_methods(["GET", "POST"])
def notificaciones(request):
    """Lista de avisos del usuario; al abrir la página se marcan como leídos."""
    datos = request.user.notificaciones.all()
    pagina = Paginator(datos, 15).get_page(request.GET.get("page"))
    sin_leer = [n.pk for n in pagina if not n.leida]
    respuesta = render(
        request,
        "tienda/notificaciones.html",
        {"page_obj": pagina, "sin_leer_ids": sin_leer, "filtros": ""},
    )
    request.user.notificaciones.filter(pk__in=sin_leer).update(leida=True)
    return respuesta


# ---------------------------------------------------------------- gestión


@administrador_required
@require_http_methods(["GET"])
def promociones(request):
    hoy = timezone.localdate()
    filas = [(p, p.vigente(hoy)) for p in Promocion.objects.all()]
    return render(request, "tienda/promociones.html", {"filas": filas})


@administrador_required
@require_http_methods(["GET", "POST"])
def promocion_form(request, pk=None):
    promocion = get_object_or_404(Promocion, pk=pk) if pk else None
    form = PromocionForm(request.POST if request.method == "POST" else None, instance=promocion)
    if request.method == "POST" and form.is_valid():
        try:
            form.save()
        except (ValidationError, IntegrityError):
            form.add_error(None, "No se pudo guardar. Revise el código y las fechas.")
        else:
            messages.success(request, "Promoción guardada.")
            return redirect("tienda:promociones")
    return render(request, "tienda/promocion_form.html", {"form": form, "promocion": promocion})


@administrador_required
@require_http_methods(["GET", "POST"])
def promocion_eliminar(request, pk):
    promocion = get_object_or_404(Promocion, pk=pk)
    if request.method == "POST":
        try:
            promocion.delete()
        except ProtectedError:
            messages.error(request, "La promoción está en uso; desactívela.")
        else:
            messages.success(request, "Promoción eliminada. Los pedidos que la usaron conservan su descuento.")
        return redirect("tienda:promociones")
    return render(request, "tienda/promocion_eliminar.html", {"promocion": promocion})


@personal_rol_required
@require_http_methods(["GET", "POST"])
def mensajes_contacto(request):
    """Bandeja de consultas de la página Contáctanos."""
    if request.method == "POST":
        MensajeContacto.objects.filter(pk=request.POST.get("mensaje")).update(atendido=True)
        messages.success(request, "Consulta marcada como atendida.")
        return redirect(reverse("tienda:mensajes") + "?" + request.GET.urlencode())
    datos = MensajeContacto.objects.all()
    if request.GET.get("ver") != "todos":
        datos = datos.filter(atendido=False)
    return render(
        request,
        "tienda/mensajes.html",
        {
            "page_obj": Paginator(datos, 15).get_page(request.GET.get("page")),
            "ver": request.GET.get("ver", ""),
            "filtros": f"ver={request.GET.get('ver', '')}",
        },
    )


# ---------------------------------------------------------------- tortas personalizadas

PREGUNTAS = (
    ("¿Con cuánta anticipación debo pedir?", "Las tortas del catálogo se preparan el mismo día. Las personalizadas necesitan al menos 3 días."),
    ("¿A qué distritos hacen delivery?", "Llegamos a 13 distritos de Arequipa; los ves al elegir la dirección en el pago. Si el tuyo no aparece, elige recojo en tienda."),
    ("¿Qué medios de pago aceptan?", "Yape (escaneando nuestro QR), tarjeta de crédito o débito, y efectivo contra entrega."),
    ("¿Puedo cancelar mi pedido?", "Sí, desde Mis pedidos, mientras siga pendiente. Una vez confirmado, escríbenos para ayudarte."),
    ("¿Tienen opciones sin azúcar o sin gluten?", "Algunas recetas se pueden adaptar. Cuéntanos en el formulario y te confirmamos antes de cotizar."),
)

GALERIA = (
    ("cumpleanos", "Cumpleaños", "torta-chocolate", "Torta de chocolate con frutos rojos"),
    ("boda", "Boda", "torta-vainilla", "Torta de vainilla de dos pisos"),
    ("infantil", "Infantil", "torta-frutos-rojos", "Torta de fresas para fiesta infantil"),
    ("aniversario", "Aniversario", "cheesecake", "Cheesecake con coulis de frambuesa"),
    ("baby", "Baby shower", "tartaleta", "Mesa de tartaletas y bocaditos"),
    ("corporativo", "Corporativo", "alfajores", "Alfajores con logo para eventos"),
)


def _whatsapp(texto):
    from urllib.parse import quote

    return f"https://wa.me/{CONTACTO['whatsapp']}?text={quote(texto)}"


@require_http_methods(["GET", "POST"])
def personalizadas(request):
    """Diseña tu torta: proceso, galería de ideas y formulario con precio estimado en vivo."""
    inicial = {}
    if request.user.is_authenticated:
        perfil = getattr(request.user, "perfil", None)
        inicial = {
            "nombre": request.user.get_full_name(),
            "correo": request.user.email,
            "telefono": perfil.telefono if perfil else "",
        }
    form = SolicitudPersonalizadaForm(request.POST if request.method == "POST" else None, initial=inicial)
    if request.method == "POST" and form.is_valid():
        solicitud = form.save(commit=False)
        d = form.cleaned_data
        solicitud.extras = d["extras"]
        solicitud.precio_estimado = estimar_personalizada(d["tamano"], d["bizcocho"], d["relleno"], d["cobertura"], d["extras"])
        if request.user.is_authenticated:
            solicitud.usuario = request.user
        solicitud.save()
        for admin in usuarios_con_rol("Administrador"):
            notificar(admin, f"Nueva solicitud de torta personalizada n.º {solicitud.pk} ({solicitud.get_ocasion_display()}).",
                      enlace=reverse("tienda:solicitud", args=[solicitud.pk]))
        return redirect(f"{reverse('tienda:personalizadas')}?enviada={solicitud.pk}#solicitud")
    enviada = None
    if request.GET.get("enviada", "").isdecimal():
        enviada = SolicitudPersonalizada.objects.filter(pk=int(request.GET["enviada"])).first()
    resumen_whatsapp = ""
    if enviada:
        resumen_whatsapp = _whatsapp(
            f"Hola, soy {enviada.nombre}. Envié la solicitud n.º {enviada.pk} para una torta de "
            f"{enviada.get_ocasion_display().lower()} el {enviada.fecha_evento:%d/%m/%Y}. "
            f"Precio estimado: S/ {enviada.precio_estimado:.2f}."
        )
    return render(
        request,
        "tienda/personalizadas.html",
        {
            "form": form,
            "galeria": GALERIA,
            "precios": tabla_precios_json(),
            "enviada": enviada,
            "whatsapp": resumen_whatsapp,
        },
    )


@cliente_required
@require_http_methods(["POST"])
def solicitud_responder(request, pk):
    """El cliente acepta o rechaza la cotización de su torta personalizada."""
    solicitud = get_object_or_404(request.user.solicitudes, pk=pk, estado=SolicitudPersonalizada.Estado.COTIZADA)
    aceptar = request.POST.get("accion") == "aceptar"
    solicitud.estado = SolicitudPersonalizada.Estado.ACEPTADA if aceptar else SolicitudPersonalizada.Estado.RECHAZADA
    solicitud.save(update_fields=["estado"])
    for admin in usuarios_con_rol("Administrador"):
        notificar(admin, f"La solicitud personalizada n.º {solicitud.pk} fue {'aceptada' if aceptar else 'rechazada'} por el cliente.",
                  enlace=reverse("tienda:solicitud", args=[solicitud.pk]))
    messages.success(request, "¡Gracias! Te contactaremos para coordinar la entrega." if aceptar else "Cotización rechazada.")
    return redirect("tienda:mis_pedidos")


@personal_rol_required
@require_http_methods(["GET"])
def solicitudes(request):
    datos = SolicitudPersonalizada.objects.all()
    estado = request.GET.get("estado", "")
    if estado in SolicitudPersonalizada.Estado.values:
        datos = datos.filter(estado=estado)
    else:
        estado = ""
    return render(
        request,
        "tienda/solicitudes.html",
        {
            "page_obj": Paginator(datos, 15).get_page(request.GET.get("page")),
            "estados": SolicitudPersonalizada.Estado.choices,
            "estado": estado,
            "filtros": f"estado={estado}",
        },
    )


@personal_rol_required
@require_http_methods(["GET", "POST"])
def solicitud(request, pk):
    """El personal revisa el diseño y envía la cotización; el cliente recibe un aviso."""
    solicitud = get_object_or_404(SolicitudPersonalizada, pk=pk)
    form = CotizacionForm(request.POST if request.method == "POST" else None, instance=solicitud)
    if request.method == "POST" and form.is_valid():
        form.save()
        if solicitud.usuario_id and solicitud.estado == SolicitudPersonalizada.Estado.COTIZADA:
            notificar(solicitud.usuario, f"Tu torta personalizada n.º {solicitud.pk} fue cotizada en S/ {solicitud.precio_cotizado:.2f}.",
                      enlace=reverse("tienda:mis_pedidos") + "#personalizadas")
        messages.success(request, "Solicitud actualizada.")
        return redirect("tienda:solicitudes")
    textos = {
        "tamano": dict(opciones(TAMANOS)), "bizcocho": dict(opciones(BIZCOCHOS)), "relleno": dict(opciones(RELLENOS)),
        "cobertura": dict(opciones(COBERTURAS)), "extras": dict(opciones(EXTRAS)),
    }
    diseno = [
        ("Tamaño", textos["tamano"].get(solicitud.tamano, solicitud.tamano)),
        ("Bizcocho", textos["bizcocho"].get(solicitud.bizcocho, solicitud.bizcocho)),
        ("Relleno", textos["relleno"].get(solicitud.relleno, solicitud.relleno)),
        ("Cobertura", textos["cobertura"].get(solicitud.cobertura, solicitud.cobertura)),
        ("Adicionales", ", ".join(textos["extras"].get(e, e) for e in solicitud.extras) or "Ninguno"),
    ]
    return render(
        request,
        "tienda/solicitud.html",
        {"solicitud": solicitud, "form": form, "diseno": diseno,
         "whatsapp": _whatsapp(f"Hola {solicitud.nombre}, te escribimos de Pastelería Mistianos por tu solicitud n.º {solicitud.pk}.")},
    )


@personal_rol_required
@require_http_methods(["GET", "POST"])
def producto_opciones(request, pk):
    """Gestión de la ficha, los tamaños con precio y los sabores de un producto."""
    producto = get_object_or_404(Producto, pk=pk)
    ficha, _ = FichaProducto.objects.get_or_create(producto=producto)
    datos = request.POST if request.method == "POST" else None
    form = FichaProductoForm(datos, instance=ficha)
    tamanos = PresentacionesFormSet(datos, instance=ficha, prefix="tamanos")
    sabores = SaboresFormSet(datos, instance=ficha, prefix="sabores")
    if request.method == "POST" and form.is_valid() and tamanos.is_valid() and sabores.is_valid():
        form.save()
        tamanos.save()
        sabores.save()
        messages.success(request, f"Opciones de {producto.nombre} guardadas.")
        return redirect("inventario:inventario")
    return render(
        request,
        "tienda/producto_opciones.html",
        {"producto": producto, "form": form, "tamanos": tamanos, "sabores": sabores},
    )
