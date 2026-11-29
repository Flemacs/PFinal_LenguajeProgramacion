<!-- Autor: Kevin Santiago Morales Zúñiga. Colaborador: Juan Velasquez. -->
# Pastelería Mistianos

Autor: Kevin Santiago Morales Zúñiga. Lenguajes de Programación, UTP.

Código fuente del sistema Django y PostgreSQL de productos, clientes y pedidos.

```text
raíz del repositorio/
|-- config/          Configuración, rutas generales, ASGI y WSGI
|-- apps/            Módulos de la aplicación
|   |-- core/        Página de inicio
|   |-- catalogo/    Productos, categorías y análisis de existencias
|   `-- pedidos/     Clientes, pedidos, stock, inferencia Datalog y panel de reportes
|-- templates/       Plantillas HTML por módulo
|-- static/          CSS e imágenes
|-- database/        Script SQL PostgreSQL
|-- manage.py        Comandos de Django
|-- iniciar.ps1      Inicio en la computadora preparada de Kevin
|-- .env.example     Plantilla de variables de entorno
`-- requirements.txt Dependencias de Python
```

En la computadora preparada de Kevin, ejecuta `./iniciar.ps1` en PowerShell y abre
http://127.0.0.1:8000. En otro equipo, usa Python 3.12 y PostgreSQL 18, instala
requirements.txt, copia .env.example a .env y configura tus propias claves. Luego:

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py cargar_demo
python manage.py cargar_clientes_demo
python manage.py runserver 127.0.0.1:8000
```

Verificación: `python manage.py test --noinput` (pruebas en PostgreSQL).
Las migraciones y los nombres de tablas conservan las etiquetas catalogo y pedidos.
Nunca publiques .env ni una copia de la base privada.

Registra, edita y elimina productos desde **Gestión**. En Django Admin, productos
y pedidos se consultan sin editar; categorías y cuentas se mantienen según permisos.
Las transiciones del pedido se definen una sola vez en `apps/pedidos/servicios.py`.

Las nueve fotografías ilustrativas se incluyen en `static/img/pasteleria/`.
La selección por nombre está en `apps/catalogo/templatetags/catalogo_imagenes.py`;
otros productos utilizan una imagen general. No se requieren servicios externos.

El informe, la presentación y las guías están en el workspace independiente
**Proyecto LdP - Documentacion**, al lado de esta carpeta. La guía completa es
`docs/instalacion.md` dentro de ese workspace y del ZIP documental.
Abre `Proyecto LdP.code-workspace` para trabajar únicamente con el programa.

## Panel de reportes y exportación

En **Panel** (`/gestion/panel/`) el personal ve pedidos por estado, ingresos
(sin pedidos cancelados), promedio por pedido, los cinco productos más vendidos y los
productos activos con stock bajo; se puede filtrar por los últimos 7, 30 o 90 días y
ajustar el umbral de stock. En **Pedidos**, el enlace *Exportar CSV* descarga los
pedidos (con el filtro de estado vigente) en un archivo que abre Excel con tildes.
