"""Configuración local. Autor: Kevin Santiago Morales Zúñiga. Colaborador: Juan Velasquez."""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Configuración del entorno y acceso local.
# Carga la configuración privada sin incorporar claves al código fuente.
load_dotenv(BASE_DIR / ".env")
SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise ImproperlyConfigured(
        "Falta SECRET_KEY. Copie .env.example a .env y defina su propia clave."
    )
DEBUG = os.getenv("DEBUG", "False").lower() == "true"
ALLOWED_HOSTS = [
    h.strip()
    for h in os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if h.strip()
]

# Aplicaciones y componentes que procesan cada solicitud.
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "apps.core.apps.CoreConfig",
    "apps.catalogo.apps.CatalogoConfig",
    "apps.pedidos.apps.PedidosConfig",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"

# Plantillas compartidas y contexto disponible para construir las páginas.
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# La aplicación utiliza exclusivamente PostgreSQL, también durante las pruebas.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("PGDATABASE", "pasteleria"),
        "USER": os.getenv("PGUSER", "pasteleria"),
        "PASSWORD": os.getenv("PGPASSWORD", ""),
        "HOST": os.getenv("PGHOST", "127.0.0.1"),
        "PORT": os.getenv("PGPORT", "5432"),
    }
}
# Validación de contraseñas de las cuentas de personal.
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Idioma, zona horaria y recursos de presentación.
LANGUAGE_CODE = "es-pe"
TIME_ZONE = "America/Lima"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Navegación de autenticación y protección de la sesión.
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "gestion"
LOGOUT_REDIRECT_URL = "inicio"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"

# Con HTTPS=True las cookies viajan solo cifradas y el navegador exige HTTPS.
if os.getenv("HTTPS", "False").lower() == "true":
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 31536000

# --- Ampliación (réplica de la guía): bloque agregado sin modificar lo anterior. ---
# Autor: Emerson Flores Calsina.
# Aplicaciones nuevas: usuarios y roles, tienda en línea, inventario, entregas y reportes.
INSTALLED_APPS += [
    "apps.usuarios.apps.UsuariosConfig",
    "apps.tienda.apps.TiendaConfig",
    "apps.inventario.apps.InventarioConfig",
    "apps.entregas.apps.EntregasConfig",
    "apps.reportes.apps.ReportesConfig",
]
# Rol, unidades del carrito y avisos sin leer disponibles en todas las plantillas.
TEMPLATES[0]["OPTIONS"]["context_processors"].append("apps.tienda.contexto.tienda")
# Acceso con usuario o con correo en todos los formularios de inicio de sesión.
AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "apps.usuarios.backends.CorreoBackend",
]
# apps/tienda/templatetags/catalogo_imagenes.py reemplaza a propósito a la biblioteca original
# del mismo nombre (fotos para los productos nuevos); se omite el aviso de nombre repetido.
SILENCED_SYSTEM_CHECKS = ["templates.W003"]
