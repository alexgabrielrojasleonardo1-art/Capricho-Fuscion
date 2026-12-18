"""Configuración base de Capricho Fusion."""

import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BASE_DIR.parent
load_dotenv(ROOT_DIR / ".env")

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "")
DEBUG = os.getenv("DJANGO_DEBUG", "False").lower() in {"1", "true", "yes"}
if not SECRET_KEY and not DEBUG:
    raise ImproperlyConfigured("DJANGO_SECRET_KEY es obligatorio cuando DEBUG está desactivado.")
ALLOWED_HOSTS = [host.strip() for host in os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if host.strip()]
render_host = os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip()
if render_host and render_host not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(render_host)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "corsheaders",
    "channels",
    "drf_spectacular",
    "usuarios.apps.UsuariosConfig",
    "catalogo",
    "operacion",
    "pedidos",
    "comandas",
    "caja",
    "auditoria",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASE_TARGET = os.getenv("DATABASE_TARGET", "local").strip().lower()
if DATABASE_TARGET not in {"local", "supabase"}:
    raise ValueError("DATABASE_TARGET debe ser 'local' o 'supabase'.")

DATABASE_PREFIX = DATABASE_TARGET.upper()
DB_CONN_MAX_AGE = int(os.getenv("DB_CONN_MAX_AGE", "0" if DATABASE_TARGET == "supabase" else "60"))
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql",
    "NAME": os.getenv(f"{DATABASE_PREFIX}_DB_NAME", "capricho_fusion" if DATABASE_TARGET == "local" else "postgres"),
    "USER": os.getenv(f"{DATABASE_PREFIX}_DB_USER", "postgres" if DATABASE_TARGET == "local" else ""),
    "PASSWORD": os.getenv(f"{DATABASE_PREFIX}_DB_PASSWORD", ""),
    "HOST": os.getenv(f"{DATABASE_PREFIX}_DB_HOST", "127.0.0.1" if DATABASE_TARGET == "local" else ""),
    "PORT": os.getenv(f"{DATABASE_PREFIX}_DB_PORT", "6543" if DATABASE_TARGET == "supabase" else "5432"),
    "CONN_MAX_AGE": DB_CONN_MAX_AGE,
    "CONN_HEALTH_CHECKS": DB_CONN_MAX_AGE > 0,
    "DISABLE_SERVER_SIDE_CURSORS": DATABASE_TARGET == "supabase",
    "OPTIONS": {"sslmode": "require"} if DATABASE_TARGET == "supabase" else {},
}}

AUTH_USER_MODEL = "usuarios.Usuario"
AUTHENTICATION_BACKENDS = ["usuarios.backends.RoleModelBackend"]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "es-pe"
TIME_ZONE = "America/Lima"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
        "usuarios.permissions.RoleModelPermissions",
    ),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_RATES": {
        "qr_menu": "120/minute",
        "qr_order": "10/minute",
        "qr_tracking": "120/minute",
    },
}
SIMPLE_JWT = {
    "AUTH_HEADER_TYPES": ("Bearer",),
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=1),
}
SPECTACULAR_SETTINGS = {
    "TITLE": "Capricho Fusion API",
    "DESCRIPTION": "API del sistema integral Capricho Fusion.",
    "VERSION": "0.1.0",
    "ENUM_NAME_OVERRIDES": {
        "EstacionesDetalleEnum": [
            ("COCINA", "Cocina"),
            ("BARRA", "Barra"),
        ],
    },
}

CORS_ALLOWED_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.getenv("CORS_ALLOWED_ORIGINS", "http://localhost:3000,http://localhost:5173").split(",")
    if origin.strip()
]
CSRF_TRUSTED_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.getenv("CSRF_TRUSTED_ORIGINS", "").split(",")
    if origin.strip()
]
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = os.getenv("DJANGO_SECURE_SSL_REDIRECT", "false" if DEBUG else "true").lower() in {"1", "true", "yes"}
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_HSTS_SECONDS = int(os.getenv("DJANGO_HSTS_SECONDS", "0" if DEBUG else "31536000"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = not DEBUG

CHANNEL_LAYER_BACKEND = os.getenv(
    "CHANNEL_LAYER_BACKEND", "memory" if DEBUG else "redis"
).strip().lower()
if CHANNEL_LAYER_BACKEND == "redis":
    redis_url = os.getenv("REDIS_URL", "").strip()
    if not redis_url:
        raise ImproperlyConfigured("REDIS_URL es obligatorio cuando CHANNEL_LAYER_BACKEND=redis.")
    CHANNEL_LAYERS = {"default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {"hosts": [redis_url]},
    }}
elif CHANNEL_LAYER_BACKEND == "memory" and DEBUG:
    # Adecuado para desarrollo de un solo proceso; producción exige Redis compartido.
    CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}
else:
    raise ImproperlyConfigured("Usa Redis en producción; memory sólo es válido con DJANGO_DEBUG=True.")
