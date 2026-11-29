"""Rutas de la tienda. Autor: Emerson Flores Calsina."""

from django.urls import path

from . import views

app_name = "tienda"

urlpatterns = [
    path("nosotros/", views.nosotros, name="nosotros"),
    path("tienda/", views.tienda, name="tienda"),
    path("productos/", views.productos, name="productos"),
    path("tienda/producto/<int:pk>/", views.producto_detalle, name="producto"),
    path("personalizadas/", views.personalizadas, name="personalizadas"),
    path("personalizadas/<int:pk>/responder/", views.solicitud_responder, name="solicitud_responder"),
    path("gestion/personalizadas/", views.solicitudes, name="solicitudes"),
    path("gestion/personalizadas/<int:pk>/", views.solicitud, name="solicitud"),
    path("gestion/productos/<int:pk>/opciones/", views.producto_opciones, name="producto_opciones"),
    path("contacto/", views.contacto, name="contacto"),
    path("carrito/", views.carrito, name="carrito"),
    path("carrito/agregar/", views.carrito_agregar, name="carrito_agregar"),
    path("carrito/actualizar/", views.carrito_actualizar, name="carrito_actualizar"),
    path("carrito/quitar/", views.carrito_quitar, name="carrito_quitar"),
    path("carrito/pagar/", views.checkout, name="checkout"),
    path("mis-pedidos/", views.mis_pedidos, name="mis_pedidos"),
    path("mis-pedidos/<int:pk>/", views.pedido, name="pedido"),
    path("mis-pedidos/<int:pk>/estado.json", views.pedido_estado, name="pedido_estado"),
    path("mis-pedidos/<int:pk>/cancelar/", views.pedido_cancelar, name="pedido_cancelar"),
    path("mis-pedidos/<int:pk>/repetir/", views.pedido_repetir, name="pedido_repetir"),
    path("mis-pedidos/<int:pk>/boleta/", views.boleta, name="boleta"),
    path("notificaciones/", views.notificaciones, name="notificaciones"),
    path("gestion/promociones/", views.promociones, name="promociones"),
    path("gestion/promociones/nueva/", views.promocion_form, name="promocion_nueva"),
    path("gestion/promociones/<int:pk>/editar/", views.promocion_form, name="promocion_editar"),
    path("gestion/promociones/<int:pk>/eliminar/", views.promocion_eliminar, name="promocion_eliminar"),
    path("gestion/mensajes/", views.mensajes_contacto, name="mensajes"),
]
