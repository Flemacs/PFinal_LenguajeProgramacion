# Pastelería Mistianos

Sistema web de gestión para la **Pastelería Mistianos**, desarrollado en **Django + PostgreSQL** como proyecto del curso de Lenguajes de Programación (UTP). Este documento unifica el README original del sistema base y la ampliación posterior, que incorpora los casos de uso, roles y tablas del modelo lógico de la guía *ProyectoFinal_PedidosPasteleria*.

---

## 1. Descripción general

Pastelería Mistianos es un sistema de productos, clientes y pedidos con:

- **Catálogo** de productos con tamaños, sabores, precios propios y ficha detallada.
- **Carrito y pago** (Yape con QR, tarjeta o efectivo; delivery o recojo).
- **Pedidos** con seguimiento de estados, historial, cancelación y repetición.
- **Entregas** con asignación de repartidor, placa y tiempos.
- **Inventario** con alertas de bajo stock y movimientos.
- **Tortas personalizadas** con cotización y aceptación por el cliente.
- **Reportes** en pantalla, CSV y JSON, y un **panel** con métricas.
- **Gestión de usuarios** por roles: Cliente, Empleado, Administrador y Repartidor.

El proyecto base (productos, clientes, pedidos, catálogo, Datalog y panel) se **conserva sin modificaciones**: la ampliación solo **agrega** aplicaciones, rutas y plantillas, marcando cada bloque nuevo con su autor.

---

## 2. Estructura del repositorio

```text
PFinal_LenguajeProgramacion/
├───config/          Configuración, rutas generales, ASGI y WSGI
├───apps/            Módulos de la aplicación
│   ├───core/        Página de inicio original
│   ├───catalogo/    Productos, categorías y análisis de existencias (CU04)
│   ├───pedidos/     Clientes, pedidos, stock, Datalog y panel de reportes
│   ├───usuarios/    Registro, login, roles y distritos (CU07)
│   ├───tienda/      Pedidos del cliente, historial, catálogo de compra personalizadas
│   ├───inventario/  Inventario, proveedores y movimientos (CU05)
│   ├───entregas/    Entregas y repartidores (CU08)
│   └───reportes/    Tipos de reporte y generación (CU06)
├───templates/       Plantillas HTML por módulo
├───static/          CSS, JS e imágenes (incluye vendor/anime y yape-qr.svg)
├───database/        Scripts SQL PostgreSQL (incluye esquema_ampliacion.sql)
├───manage.py        Comandos de Django
├───iniciar.ps1      Inicio en la computadora preparada del autor
├───.env.example     Plantilla de variables de entorno
└───requirements.txt Dependencias de Python
```

> **Nota:** Las migraciones y los nombres de tablas conservan las etiquetas `catalogo` y `pedidos` originales.

---

## 3. Requisitos

- **Python 3.12**
- **PostgreSQL 18**
- Dependencias de `requirements.txt` (Django, psycopg, pyDatalog, NumPy, Pandas, entre otras)

---

## 4. Instalación y puesta en marcha

### 4.1 En la computadora preparada del autor

```powershell
./iniciar.ps1
```

Luego abrir <http://127.0.0.1:8000>.

### 4.2 En otro equipo

1. Instalar dependencias:

   ```bash
   pip install -r requirements.txt
   ```

2. Copiar `.env.example` a `.env` y configurar las claves propias (base de datos, secreto, etc.).

3. Crear la base y aplicar migraciones:

   ```bash
   python manage.py migrate
   ```

4. Crear superusuario (opcional si se usa `reiniciar_datos`):

   ```bash
   python manage.py createsuperuser
   ```

5. Cargar datos de demostración (dos alternativas):

   **Opción A — Datos base originales:**

   ```bash
   python manage.py cargar_demo
   python manage.py cargar_clientes_demo
   ```

   **Opción B — Reinicio completo con todos los datos de la ampliación** (crea tablas, vacía la base y carga fixtures; pide confirmación):

   ```bash
   python manage.py reiniciar_datos
   ```

6. Levantar el servidor:

   ```bash
   python manage.py runserver 127.0.0.1:8000
   ```

7. Abrir <http://127.0.0.1:8000>.

> **Seguridad:** Nunca publiques `.env` ni una copia de la base privada.

---

## 5. Verificación

```bash
python manage.py test --noinput
```

**95 pruebas en PostgreSQL**: las 37 originales más 58 nuevas (`apps/*/tests.py` de cada módulo nuevo). Las 37 originales siguen pasando sin cambios.

---

## 6. Cuentas de demostración

Todas las cuentas usan la contraseña **`Pasteles-Demo-2026`** y permiten ingresar con **usuario o correo**.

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

Los demás clientes se ven en **Gestión → Más gestión → Usuarios**.

> El comando `reiniciar_datos` **borra todo** lo que haya en la base configurada y deja exactamente estos datos; puede repetirse cuando se quiera volver al estado inicial.

### 6.1 Datos incluidos

`apps/tienda/fixtures/datos_mistiniano.json` (ficticios con apariencia real):

- 40 clientes con cuenta y 10 telefónicos de Arequipa.
- 26 productos (los 8 originales + 18 nuevos: torta de lúcuma, red velvet, pionono de manjar, chocotejas, etc.).
- 4 proveedores, 4 promociones y 10 solicitudes de tortas personalizadas.
- Unos 4 meses de actividad: 260 pedidos (Yape, tarjeta y efectivo), 144 entregas, movimientos de inventario, avisos y mensajes.

> Los correos usan dominios reales (gmail, hotmail, outlook, mistianos.com), pero **el sistema no envía correos**: solo se muestran en pantalla.

---

## 7. Roles y páginas por rol

### Visitante y Cliente
Nosotros, Catálogo (página única de compra; `/productos/` redirige a ella), ficha del producto (tamaño, sabor, dedicatoria), Personalizadas, Contacto, Carrito, Pago (delivery o recojo; efectivo, Yape con QR o tarjeta; código de promoción), Mis pedidos (historial, seguimiento en vivo, cancelar si está pendiente, repetir pedido, boleta) y Avisos.

### Empleado
Todo lo original más **Inventario, Movimientos, Proveedores, Mensajes de contacto, Tortas personalizadas (cotizar)** y **«Tamaños y sabores»** de cada producto (menú «Más gestión»).

### Administrador
Todo lo anterior más **Entregas, Promociones, Reportes y Usuarios**.

### Repartidor
**Mis entregas**: salir, confirmar entrega, reportar incidencia.

---

## 8. Paradigmas y temas del curso aplicados

| Tema | Dónde |
| --- | --- |
| **Programación lógica (pyDatalog)** | `tienda/logica.py` (productos alternativos), `inventario/logica.py` (reponer, agotado), `entregas/logica.py` (repartidores libres, con negación `~`); se reutiliza la regla `cubre(P, Q)` original al comprar. |
| **Programación funcional** | `tienda/funciones.py`: funciones puras, `reduce`, `lambda`, `filter`, algoritmo de Luhn, `namedtuple`; decorador `rol_required` en `usuarios/permisos.py`. |
| **POO (S15)** | Clase `Carrito` (constructor, atributo protegido, `@staticmethod`, `@classmethod`, `@property`, `__len__`, `__iter__`); herencia de formularios y modelos; polimorfismo en `boleta_de`. |
| **Cadenas y condicionales (S12)** | `match/case` en pago, inventario, acceso por rol y acciones del repartidor; `split/join/title/upper/isalnum`. |
| **Estructuras (S13–S14)** | Tuplas, listas y diccionarios por comprensión, `defaultdict`, generadores (`yield`), `enumerate`, `zip`, `while`. |
| **NumPy (S16)** | Máscaras booleanas, `np.where`, `mean/median/std`, broadcasting en gráficos (`reportes/analisis.py`, `inventario/views.py`, `entregas/views.py`). |
| **Pandas (S17)** | `DataFrame`, `loc`, `groupby/agg` (dividir-aplicar-combinar), `crosstab` en `reportes/analisis.py`. |

---

## 9. Generar datos distintos (opcional)

```bash
python manage.py cargar_datos_prueba --clave "UnaClaveLarga2026"
```

Genera los datos desde cero en una base recién migrada. Opciones: `--clientes`, `--pedidos`, `--dias` y `--semilla`. Así se creó el archivo de datos incluido.

---

## 10. Créditos

- **Autor:** Kevin Santiago Morales Zúñiga
- **Autor 2:** Emerson Flores Calsina
- **Colaborador:** Juan Velasquez
- **Curso:** Lenguajes de Programación — Universidad Tecnológica del Perú (UTP)
- **Stack:** Django · Python 3.12 · PostgreSQL 18 · NumPy · Pandas · pyDatalog · anime.js