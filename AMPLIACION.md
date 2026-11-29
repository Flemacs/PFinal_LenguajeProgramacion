<!-- Autor: Emerson Flores Calsina. -->
# Pastelería Mistiniano: réplica de la guía «Pedidos de Pastelería»

## Inicio rápido (datos ya cargados)

Con Python, PostgreSQL y el `.env` configurados como indica el `README.md` original:

```bash
pip install -r requirements.txt
python manage.py reiniciar_datos        # crea las tablas, vacía la base y carga los datos (pide confirmación)
python manage.py runserver 127.0.0.1:8000
```

Abra http://127.0.0.1:8000. **Todas las cuentas usan la contraseña `Pasteles-Demo-2026`**
y se puede ingresar con el usuario o con el correo.

| Rol | Usuario | Correo | Nombre |
| --- | --- | --- | --- |
| Administrador (y superusuario) | `admin` | admin@mistianos.com | Patricia Valdivia Begazo |
| Empleado | `empleado` | empleado@mistianos.com | Gonzalo Rivera Begazo |
| Empleado | `empleado2` | empleado2@mistianos.com | Diego Rodrigo Núñez Málaga |
| Repartidor | `repartidor` | repartidor@mistianos.com | Valeria Pinto Apaza |
| Repartidor | `repartidor2` | repartidor2@mistianos.com | Diana Cornejo Begazo |
| Repartidor | `repartidor3` | repartidor3@mistianos.com | Gonzalo Juan Llerena Mamani |
| Cliente frecuente | `gabriela.cornejo` | gabriela.cornejo@gmail.com | Gabriela Cornejo Málaga (24 pedidos) |
| Cliente | `carlos.linares` | carloslinares16@gmail.com | Carlos Jesús Linares Flores (16 pedidos) |
| Cliente reciente | `karina.zegarra` | karinazegarra23@gmail.com | Karina Zegarra Begazo (1 pedido) |

Los otros clientes se ven en Gestión → Más gestión → Usuarios. `reiniciar_datos` borra todo lo
que haya en la base configurada y deja exactamente estos datos; se puede repetir cuando se quiera
volver al estado inicial.

**Datos incluidos** (`apps/tienda/fixtures/datos_mistiniano.json`, ficticios con apariencia real):
40 clientes con cuenta y 10 telefónicos de Arequipa, 26 productos (los 8 originales y 18 nuevos,
como Torta de lúcuma, Red velvet, Pionono de manjar y Chocotejas), 4 proveedores, 4 promociones y
10 solicitudes de tortas personalizadas y
unos 4 meses de actividad: 260 pedidos (Yape, tarjeta y efectivo), 144 entregas, movimientos de inventario, avisos y mensajes.
Los correos usan dominios reales (gmail, hotmail, outlook, mistianos.com), pero el sistema no envía
correos: solo se muestran en pantalla.

**Recorrido para la sustentación:** `karina.zegarra` elige tamaño y sabor en el Catálogo (paga con Yape escaneando el
QR) → `empleado` confirma el pedido en Pedidos → `admin` lo asigna en Entregas → `repartidor` sale y
confirma la entrega → `karina.zegarra` ve cada cambio en Mis pedidos y en Avisos → `admin` genera
los reportes. Para lo nuevo: `karina.zegarra` diseña una torta en Personalizadas → `admin` la
cotiza en Más gestión → Tortas personalizadas → la clienta la acepta en Mis pedidos.

## Qué agrega esta versión

Esta ampliación agrega al sistema lo que pide la guía *ProyectoFinal_PedidosPasteleria*:
los 8 casos de uso, los roles Cliente, Empleado, Administrador y Repartidor, y las
tablas del modelo lógico. Todo está hecho en Django, Python y PostgreSQL, igual que el proyecto original.

## Qué se modificó del proyecto original

No se modificó ni se borró ninguna línea existente. Solo se **agregaron** líneas en tres
archivos, para conectar los módulos nuevos. Cada bloque agregado está marcado con el autor:

| Archivo | Qué se agregó |
| --- | --- |
| `config/settings.py` | Bloque final: las 5 aplicaciones nuevas, el procesador de contexto, el acceso con correo (`apps/usuarios/backends.py`) y el aviso silenciado de la biblioteca de fotos. |
| `config/urls.py` | Bloque final: la landing como página principal y las rutas de las aplicaciones nuevas. |
| `templates/base.html` | 2 líneas: la hoja `ampliacion.css` y la navegación `ampliacion/nav.html`. |

Las 37 pruebas originales siguen pasando sin cambios.

## Módulos nuevos (`apps/`)

| Aplicación | Casos de uso | Tablas de la guía |
| --- | --- | --- |
| `usuarios` | Registro, inicio de sesión, CU07 Gestionar Usuarios | Rol, Usuario (perfil), Distrito |
| `tienda` | CU01 Registrar Pedido, CU02 Estado del pedido, CU03 Historial, Nosotros, Tienda, Productos, Contacto | PedidoEntrega (InfoPedido), Promocion, HistorialEstadoPedido |
| `inventario` | CU05 Gestionar Inventario (alerta de bajo stock) | Inventario, Proveedor, HistorialInventario |
| `entregas` | CU08 Gestionar Entregas (repartidor, placa, tiempos) | Entrega |
| `reportes` | CU06 Generar Reportes (pantalla, CSV y JSON) | TipoReporte, Reporte |

CU04 Gestionar Productos ya existía (`apps/catalogo`) y se reutiliza tal cual.
El script SQL de las 14 tablas nuevas está en `database/esquema_ampliacion.sql`.

### Páginas por rol

- **Visitante y cliente:** Nosotros, Catálogo (una sola página de compra; `/productos/` redirige a ella), ficha del
  producto (tamaño, sabor y dedicatoria), Personalizadas, Contacto, Carrito,
  Pago (delivery o recojo; efectivo, Yape con QR o tarjeta; código de promoción), Mis pedidos
  (historial, seguimiento que se actualiza solo, cancelar si está pendiente, repetir pedido, boleta) y Avisos.
- **Empleado:** lo original más Inventario, Movimientos, Proveedores, Mensajes de contacto, Tortas personalizadas
  (cotizar) y «Tamaños y sabores» de cada producto (menú «Más gestión»).
- **Administrador:** lo anterior más Entregas, Promociones, Reportes y Usuarios.
- **Repartidor:** Mis entregas (salir, confirmar entrega, reportar incidencia).

## Paradigmas y temas del curso en el código nuevo

| Tema | Dónde |
| --- | --- |
| Programación lógica (pyDatalog) | `tienda/logica.py` (productos alternativos), `inventario/logica.py` (reponer, agotado), `entregas/logica.py` (repartidores libres, con negación `~`). Además se reutiliza la regla `cubre(P, Q)` original al comprar. |
| Programación funcional | `tienda/funciones.py`: funciones puras, `reduce` y `lambda`, `filter`, algoritmo de Luhn, `namedtuple`; decorador de orden superior `rol_required` en `usuarios/permisos.py`. |
| POO (S15) | Clase `Carrito` (constructor, atributo protegido, `@staticmethod`, `@classmethod`, `@property`, `__len__`, `__iter__`); herencia de formularios y modelos; polimorfismo en `boleta_de`. |
| Cadenas y condicionales (S12) | `match/case` en pago, inventario, acceso por rol y acciones del repartidor; `split/join/title/upper/isalnum`. |
| Estructuras (S13-S14) | Tuplas, listas y diccionarios por comprensión, `defaultdict`, generadores (`yield`), `enumerate`, `zip`, `while`. |
| NumPy (S16) | Máscaras booleanas, `np.where`, `mean/median/std`, broadcasting en los gráficos (`reportes/analisis.py`, `inventario/views.py`, `entregas/views.py`). |
| Pandas (S17) | `DataFrame`, `loc`, `groupby/agg` (dividir-aplicar-combinar), `crosstab` en `reportes/analisis.py`. |

## Página principal y estilo

- La página principal (`/`) ahora es una **landing page** (`templates/tienda/inicio.html`):
  portada, datos del servicio, lo más pedido con compra directa, categorías, cómo hacer un
  pedido, promoción vigente, zona de reparto y llamado final. La ruta se agrega al inicio de
  `config/urls.py`; la vista y la plantilla originales de inicio se conservan sin cambios.
- Todas las páginas nuevas usan el mismo estilo del proyecto original (crema, café, vino y
  títulos Georgia). `static/css/ampliacion.css` solo agrega clases nuevas.
- `static/js/interfaz.js`: evita el doble envío de formularios, permite cerrar mensajes y cierra
  el menú de gestión con un clic fuera o con Escape.

## Catálogo, tamaños y sabores

- **Una sola página de compra:** Catálogo y Tienda eran lo mismo, así que el menú lleva a
  `/tienda/` y la ruta `/productos/` redirige allí conservando la búsqueda.
- **Ficha del producto** (`/tienda/producto/<id>/`): tamaños con porciones y **precio propio**
  (el total cambia al elegir), sabores o rellenos, dedicatoria gratis, ingredientes, alérgenos y
  productos relacionados. Tablas nuevas: `FichaProducto`, `Presentacion`, `Sabor` y
  `OpcionDetalle` (guarda en cada línea del pedido el tamaño, sabor y dedicatoria elegidos).
  El personal las edita en Gestión → producto → «Tamaños y sabores» o en el admin de Django.
- En el carrito hay una línea por producto (la tabla original `DetallePedido` no permite repetir
  un producto en el mismo pedido); elegir otro tamaño reemplaza la línea.

## Tortas personalizadas

`/personalizadas/`: proceso en 4 pasos, galería de ideas filtrable por ocasión y formulario por
pasos (datos, ocasión y fecha con 3 días de anticipación, tamaño, bizcocho, relleno, cobertura y
extras). El **precio estimado** se calcula al instante en el navegador y se vuelve a calcular en el
servidor (`estimar_personalizada` en `apps/tienda/funciones.py`). Al enviar, el administrador recibe
un aviso, la cotiza en «Tortas personalizadas» y el cliente la acepta o rechaza en Mis pedidos.
También puede seguir la conversación por WhatsApp con un mensaje ya escrito.

## Contacto

`/contacto/`: WhatsApp, teléfono, correo, dirección y horario; formulario con motivo (consulta,
pedido para evento, reclamo, etc.) que también puede enviarse por WhatsApp, y preguntas
frecuentes desplegables. Los datos están en `CONTACTO` de `apps/tienda/funciones.py`.

## Animaciones (anime.js)

`static/vendor/anime/anime.min.js` (anime.js 3.2.2, licencia MIT, incluido en el proyecto para no
depender de internet) y `static/js/animaciones.js`: entrada de la portada, aparición de tarjetas
al hacer scroll, cambio de precio al elegir tamaño, salto del contador del carrito al agregar,
línea de tiempo del seguimiento y animación del
precio estimado. Solo se usa en las páginas del cliente y se desactiva si el sistema pide
reducir el movimiento.

## Pago con Yape

Al elegir Yape en el pago se muestra el QR de la pastelería con su número y el monto exacto. El
cliente paga desde su app y escribe su celular y el número de operación; la boleta guarda solo los
últimos dígitos. El QR incluido es de demostración: para usar el real, reemplace
`static/img/yape-qr.svg` (o cambie el nombre del archivo en `templates/tienda/checkout.html`) y los
datos `YAPE_TITULAR` y `YAPE_NUMERO` de `apps/tienda/funciones.py`. Los métodos de pago son Yape,
tarjeta y efectivo.

## Fotos de los productos

`apps/tienda/templatetags/catalogo_imagenes.py` reemplaza a la biblioteca original del mismo nombre:
los 8 productos originales conservan su foto y los nuevos reciben la más parecida según su nombre
(una torta de lúcuma usa la foto de torta de vainilla; las chocotejas, la de brownies).

## Generar datos distintos (opcional)

`python manage.py cargar_datos_prueba --clave "UnaClaveLarga2026"` genera los datos desde cero en una
base recién migrada (opciones `--clientes`, `--pedidos`, `--dias` y `--semilla`). Así se creó el
archivo de datos incluido.

## Pruebas

```bash
python manage.py test --noinput
```

95 pruebas en PostgreSQL: las 37 originales más 58 nuevas (`apps/*/tests.py` de cada módulo nuevo).
