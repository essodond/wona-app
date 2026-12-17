"""Configuration Django de l'API Wona.

Les valeurs de développement permettent de lancer les tests sans service
externe. En production, les secrets, hôtes et origines doivent être fournis par
l'environnement.
"""

import os
import re
from datetime import timedelta
from pathlib import Path

import dj_database_url
from decouple import Csv, config
from django.core.exceptions import ImproperlyConfigured


BASE_DIR = Path(__file__).resolve().parent.parent

# Sécurité par défaut : le mode debug doit être activé explicitement en local.
DEBUG = config("DEBUG", default=False, cast=bool)
if DEBUG and any(
    os.environ.get(nom) for nom in ("RAILWAY_ENVIRONMENT", "RAILWAY_ENVIRONMENT_NAME")
):
    raise ImproperlyConfigured("DEBUG ne doit jamais être activé sur Railway.")
_development_secret = "dev-only-change-me-before-production"
SECRET_KEY = config("SECRET_KEY", default=_development_secret)
if not DEBUG and SECRET_KEY == _development_secret:
    raise ImproperlyConfigured("SECRET_KEY doit être définie en production.")

ALLOWED_HOSTS = config(
    "ALLOWED_HOSTS",
    default="localhost,127.0.0.1,10.131.219.200",
    cast=Csv(),
)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "core",
    "accounts",
    "vendeurs",
    "livreurs",
    "courses",
    "paiements",
]

# File de tâches en base (django-tasks-db / django.tasks natif de Django 6).
# Désactivée par défaut : les tâches s'exécutent alors immédiatement (tests,
# développement). En production, activer TACHES_BASE_DE_DONNEES et lancer le
# worker « python manage.py db_worker ».
TACHES_BASE_DE_DONNEES = config("TACHES_BASE_DE_DONNEES", default=False, cast=bool)
if TACHES_BASE_DE_DONNEES:
    INSTALLED_APPS.append("django_tasks_db")
    TASKS = {
        "default": {
            "BACKEND": "django_tasks_db.backend.DatabaseBackend",
        }
    }

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "core.middleware.LimiteTailleRequeteMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    }
]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASE_URL = config("DATABASE_URL", default="")
if DATABASE_URL:
    DATABASES = {
        "default": dj_database_url.parse(
            DATABASE_URL,
            conn_max_age=config("DB_CONN_MAX_AGE", default=60, cast=int),
            conn_health_checks=True,
        )
    }
elif config("DB_NAME", default=""):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": config("DB_NAME"),
            "USER": config("DB_USER"),
            "PASSWORD": config("DB_PASSWORD"),
            "HOST": config("DB_HOST", default="127.0.0.1"),
            "PORT": config("DB_PORT", default="5432"),
            "CONN_MAX_AGE": config("DB_CONN_MAX_AGE", default=60, cast=int),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_USER_MODEL = "accounts.Utilisateur"
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

# Nombre de proxys de confiance devant l'API (Railway : 1, à confirmer).
# L'adresse cliente est lue à cette position dans X-Forwarded-For : un client
# ne peut donc pas choisir son identité pour contourner les limites de débit.
NUM_PROXIES = config("NUM_PROXIES", default=0 if DEBUG else 1, cast=int)

REST_FRAMEWORK = {
    "NUM_PROXIES": NUM_PROXIES,
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
        "rest_framework.throttling.ScopedRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "120/hour",
        "user": "1200/hour",
        "otp": "5/minute",
        "otp_verify": "10/minute",
        "admin_login": "5/minute",
        "uploads": "20/hour",
        "delivery_pin": "5/minute",
        "places": "600/hour",
        "paiement": "10/minute",
        "webhook": "300/minute",
    },
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 25,
    "EXCEPTION_HANDLER": "core.exceptions.api_exception_handler",
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=14),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "CHECK_USER_IS_ACTIVE": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "ISSUER": "wona-api",
}

LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "Africa/Lome"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
    },
}
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# Stockage objet privé compatible S3 (Cloudflare R2). Sans STORAGE_S3_BUCKET,
# les fichiers restent sur le disque local (développement et tests).
STORAGE_S3_BUCKET = config("STORAGE_S3_BUCKET", default="").strip()
STORAGE_S3_ENDPOINT_URL = config("STORAGE_S3_ENDPOINT_URL", default="").strip()
STORAGE_S3_ACCESS_KEY_ID = config("STORAGE_S3_ACCESS_KEY_ID", default="").strip()
STORAGE_S3_SECRET_ACCESS_KEY = config(
    "STORAGE_S3_SECRET_ACCESS_KEY", default=""
).strip()
STORAGE_S3_REGION = config("STORAGE_S3_REGION", default="auto").strip()
# Durée de validité des URL signées (10 minutes par défaut).
STORAGE_URL_EXPIRE_SECONDS = config(
    "STORAGE_URL_EXPIRE_SECONDS", default=600, cast=int
)
if STORAGE_S3_BUCKET:
    if not (
        STORAGE_S3_ENDPOINT_URL
        and STORAGE_S3_ACCESS_KEY_ID
        and STORAGE_S3_SECRET_ACCESS_KEY
    ):
        raise ImproperlyConfigured(
            "STORAGE_S3_BUCKET exige STORAGE_S3_ENDPOINT_URL, "
            "STORAGE_S3_ACCESS_KEY_ID et STORAGE_S3_SECRET_ACCESS_KEY."
        )
    STORAGES["default"] = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": STORAGE_S3_BUCKET,
            "endpoint_url": STORAGE_S3_ENDPOINT_URL,
            "access_key": STORAGE_S3_ACCESS_KEY_ID,
            "secret_key": STORAGE_S3_SECRET_ACCESS_KEY,
            "region_name": STORAGE_S3_REGION,
            "signature_version": "s3v4",
            "default_acl": None,
            "querystring_auth": True,
            "querystring_expire": STORAGE_URL_EXPIRE_SECONDS,
            "file_overwrite": False,
        },
    }
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

DATA_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024
# Taille maximale d'une requête HTTP (en-tête Content-Length), fichiers et
# champs compris. Refusée en 413 avant tout téléchargement en mémoire.
LIMITE_REQUETE_OCTETS = config(
    "LIMITE_REQUETE_OCTETS", default=8 * 1024 * 1024, cast=int
)

CORS_ALLOWED_ORIGINS = config(
    "CORS_ALLOWED_ORIGINS",
    default=(
        "http://localhost:3000,http://localhost:5173,"
        "http://localhost:8081,http://127.0.0.1:8081,"
        "http://10.131.219.200:8081"
    ),
    cast=Csv(),
)
CORS_ALLOW_CREDENTIALS = False
CSRF_TRUSTED_ORIGINS = config(
    "CSRF_TRUSTED_ORIGINS",
    default="",
    cast=Csv(),
)

OTP_TTL_SECONDS = config("OTP_TTL_SECONDS", default=300, cast=int)
OTP_DEBUG_RETURN_CODE = config("OTP_DEBUG_RETURN_CODE", default=DEBUG, cast=bool)
OTP_MAX_DEMANDES_15_MIN = config("OTP_MAX_DEMANDES_15_MIN", default=3, cast=int)
OTP_MAX_DEMANDES_JOUR = config("OTP_MAX_DEMANDES_JOUR", default=10, cast=int)
OTP_TEST_CODE = config("OTP_TEST_CODE", default="").strip()
if OTP_TEST_CODE and not re.fullmatch(r"\d{6}", OTP_TEST_CODE):
    raise ImproperlyConfigured("OTP_TEST_CODE doit contenir exactement 6 chiffres.")
# Numéros autorisés à utiliser le code de test (8 chiffres, séparés par des
# virgules). Obligatoire hors debug : le code partagé n'ouvre jamais un compte
# réel.
OTP_TEST_NUMEROS = [
    "+228" + re.sub(r"\D", "", numero)[-8:]
    for numero in config("OTP_TEST_NUMEROS", default="", cast=Csv())
    if re.sub(r"\D", "", numero)
]
if OTP_TEST_CODE and not DEBUG and not OTP_TEST_NUMEROS:
    raise ImproperlyConfigured(
        "OTP_TEST_CODE exige OTP_TEST_NUMEROS en production."
    )
if not DEBUG and OTP_DEBUG_RETURN_CODE:
    raise ImproperlyConfigured(
        "OTP_DEBUG_RETURN_CODE doit être désactivé en production."
    )

SMS_PROVIDER_URL = config("SMS_PROVIDER_URL", default="")
SMS_PROVIDER_TOKEN = config("SMS_PROVIDER_TOKEN", default="")
SMS_SENDER = config("SMS_SENDER", default="WONA")
SMS_TIMEOUT_SECONDS = config("SMS_TIMEOUT_SECONDS", default=8, cast=int)
if not DEBUG and not SMS_PROVIDER_URL and not (OTP_TEST_CODE and OTP_TEST_NUMEROS):
    raise ImproperlyConfigured(
        "SMS_PROVIDER_URL doit être définie en production pour l'authentification OTP."
    )

# Paiements Mobile Money (décision D-01). Le prestataire simulé ne déplace
# aucun argent : hors debug, il doit être autorisé explicitement (campagne de
# test fermée) et ne doit jamais servir à des paiements réels.
PAIEMENT_PRESTATAIRE = config("PAIEMENT_PRESTATAIRE", default="simule")
PAIEMENT_SIMULE_AUTORISE = config("PAIEMENT_SIMULE_AUTORISE", default=DEBUG, cast=bool)
PAIEMENT_SIMULE_AUTO_CONFIRMER = config(
    "PAIEMENT_SIMULE_AUTO_CONFIRMER", default=DEBUG, cast=bool
)
PAIEMENT_SIMULE_SECRET = config(
    "PAIEMENT_SIMULE_SECRET", default="dev-only-secret-de-signature-simule"
)
_secret_simule_dev = "dev-only-secret-de-signature-simule"
if PAIEMENT_PRESTATAIRE == "simule" and not DEBUG:
    if not PAIEMENT_SIMULE_AUTORISE:
        raise ImproperlyConfigured(
            "Le prestataire de paiement simulé exige PAIEMENT_SIMULE_AUTORISE=True "
            "hors debug ; configurez un prestataire réel pour la production."
        )
    if PAIEMENT_SIMULE_SECRET == _secret_simule_dev or len(PAIEMENT_SIMULE_SECRET) < 32:
        raise ImproperlyConfigured(
            "PAIEMENT_SIMULE_SECRET doit être un secret propre d'au moins 32 caractères."
        )
    if PAIEMENT_SIMULE_AUTO_CONFIRMER:
        raise ImproperlyConfigured(
            "PAIEMENT_SIMULE_AUTO_CONFIRMER est interdit hors debug : un livreur "
            "partirait sans paiement confirmé par un administrateur."
        )
# Frais du prestataire refacturés au vendeur. Valeurs prudentes à remplacer
# par la grille contractuelle (encaissement et transfert).
PAIEMENT_FRAIS_POURCENTAGE = config(
    "PAIEMENT_FRAIS_POURCENTAGE", default=3, cast=float
)
PAIEMENT_FRAIS_FIXE = config("PAIEMENT_FRAIS_FIXE", default=0, cast=int)
# Envoi du PIN par SMS au destinataire (décision D-04, désactivé par défaut).
PIN_SMS_DESTINATAIRE = config("PIN_SMS_DESTINATAIRE", default=False, cast=bool)

# Délais de service (décision D-05). Une demande sans livreur expire au bout
# de DELAI_EXPIRATION_COURSE_MIN ; un livreur qui n'est pas arrivé au retrait
# dans DELAI_ARRIVEE_RETRAIT_MIN rend la course aux livreurs disponibles.
DELAI_EXPIRATION_COURSE_MIN = config(
    "DELAI_EXPIRATION_COURSE_MIN", default=60, cast=int
)
DELAI_ARRIVEE_RETRAIT_MIN = config(
    "DELAI_ARRIVEE_RETRAIT_MIN", default=45, cast=int
)

EXPO_PUSH_ENABLED = config("EXPO_PUSH_ENABLED", default=False, cast=bool)
EXPO_PUSH_URL = config(
    "EXPO_PUSH_URL",
    default="https://exp.host/--/api/v2/push/send",
)
EXPO_PUSH_RECEIPTS_URL = config(
    "EXPO_PUSH_RECEIPTS_URL",
    default="https://exp.host/--/api/v2/push/getReceipts",
)
EXPO_ACCESS_TOKEN = config("EXPO_ACCESS_TOKEN", default="")

# La cle reste exclusivement sur l'API Django. Elle ne doit jamais etre
# exposee dans EXPO_PUBLIC_* ni integree au bundle de l'application mobile.
GOOGLE_MAPS_API_KEY = config("GOOGLE_MAPS_API_KEY", default="")

SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
if not DEBUG:
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = config("SECURE_HSTS_SECONDS", default=31536000, cast=int)
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "jsonish": {
            "format": "{asctime} {levelname} {name} {message}",
            "style": "{",
        }
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "jsonish",
        }
    },
    "root": {"handlers": ["console"], "level": "INFO"},
}
