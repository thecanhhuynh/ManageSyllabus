from pathlib import Path
import atexit
import os
import shutil
import sys
import tempfile

BASE_DIR = Path(__file__).resolve().parent.parent
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
if "test" in sys.argv:
    MEDIA_ROOT = Path(tempfile.mkdtemp(prefix="managesyllabus_test_media_"))
    atexit.register(shutil.rmtree, MEDIA_ROOT, ignore_errors=True)
SECRET_KEY = os.getenv(
    'DJANGO_SECRET_KEY',
    'django-insecure-xip=nlds614968_x=o4yy4i&w9zjkp*7)knb^67ux_td=3-1rh',
)

DEBUG = os.getenv('DJANGO_DEBUG', 'true').lower() == 'true'

ALLOWED_HOSTS = [
    h.strip() for h in os.getenv('DJANGO_ALLOWED_HOSTS', '*').split(',') if h.strip()
]
USE_X_FORWARDED_HOST = True
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
CORS_ALLOWED_ORIGINS = ["http://localhost:3000", "http://127.0.0.1:3000",]

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'syllabuses.apps.SyllabusesConfig',
    'ckeditor',
    'ckeditor_uploader',
    'rest_framework',
    'django_filters',
    'drf_yasg',
    'oauth2_provider',
    'corsheaders'
]

AUTH_USER_MODEL = 'syllabuses.User'
CORS_ALLOW_ALL_ORIGINS = (
    True
)
CORS_ALLOW_CREDENTIALS = True
MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'syllabusapp.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'syllabusapp.wsgi.application'

import pymysql

pymysql.install_as_MySQLdb()

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': os.getenv('DATABASE_NAME', 'managesyllabusv2'),
        'USER': os.getenv('DATABASE_USER', 'root'),
        'PASSWORD': os.getenv('DATABASE_PASSWORD', '123456'),
        'HOST': os.getenv('DATABASE_HOST', ''),
        'PORT': os.getenv('DATABASE_PORT', '3306'),
        'CONN_MAX_AGE': 0 if 'test' in sys.argv else int(os.getenv('DB_CONN_MAX_AGE', '0')),
        'CONN_HEALTH_CHECKS': True,
    }
}

DJANGO_INTERNAL_URL = os.getenv('DJANGO_INTERNAL_URL', 'http://host.docker.internal:8000')

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

LANGUAGE_CODE = 'vi'

TIME_ZONE = 'Asia/Ho_Chi_Minh'

USE_I18N = True

USE_TZ = True

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

CKEDITOR_UPLOAD_PATH = "images/ckeditors/"

REST_FRAMEWORK = {
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'services.auth.token_auth_cache.CachedOAuth2Authentication',
        'rest_framework.authentication.SessionAuthentication',
        'rest_framework.authentication.BasicAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    'DEFAULT_THROTTLE_CLASSES': (
        'syllabuses.core.throttles.ReadGreedyThrottle',
    ),
    'EXCEPTION_HANDLER': 'syllabuses.core.exception_handler.custom_exception_handler',
    'DEFAULT_RENDERER_CLASSES': (
        'syllabuses.core.renderers.StandardMessageRenderer',
        'rest_framework.renderers.BrowsableAPIRenderer',
    ),
}

import sys
IS_TESTING = 'test' in sys.argv
RATE_LIMIT_ENABLED = not IS_TESTING

import cloudinary
import cloudinary.uploader
import cloudinary.api

cloudinary.config(
    cloud_name="dpl8syyb9",
    api_key="423338349327346",
    api_secret="zfwveRcXlclSOKM7mqSU2j0421c",
    api_proxy="http://proxy.server:3128"
)
CLIENT_ID = "ivb9uKsLIPFr5u9kRFSZYAG9xadcbKD9woDUXn3O"
CLIENT_SECRET = "e3V5YCrisUHseVSgS5qkEjoGev7VDq3xGI2uVnQHENjWXAhthk7pTUdEYl8iUJLtghJRExGnnr9IxIzueo2yh6rm4opZ2BHVdPpOgiwhiNckBL7YWyLFHhKwOwUN9TUm"


REDIS_HOST = os.getenv("REDIS_HOST", "127.0.0.1")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_PUBSUB_DB = int(os.getenv("REDIS_PUBSUB_DB", "0"))
REDIS_CACHE_DB = int(os.getenv("REDIS_CACHE_DB", "1"))

SSE_HEARTBEAT_SECONDS = float(os.getenv("SSE_HEARTBEAT_SECONDS", "20.0"))
SSE_MAX_CONNECTIONS_PER_USER = int(os.getenv("SSE_MAX_CONNECTIONS_PER_USER", "5"))
SSE_QUEUE_MAX_SIZE = int(os.getenv("SSE_QUEUE_MAX_SIZE", "100"))
METRICS_ENABLED = os.getenv("METRICS_ENABLED", "true").lower() == "true"
GOTENBERG_URL = os.getenv("GOTENBERG_URL", "http://127.0.0.1:3001")
GOTENBERG_TIMEOUT = float(os.getenv("GOTENBERG_TIMEOUT", "30.0"))


if IS_TESTING:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "syllabus-test-cache",
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django_redis.cache.RedisCache",
            "LOCATION": f"redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_CACHE_DB}",
            "OPTIONS": {
                "CLIENT_CLASS": "django_redis.client.DefaultClient",
                "IGNORE_EXCEPTIONS": True,
                "SOCKET_CONNECT_TIMEOUT": 1,
                "SOCKET_TIMEOUT": 2,
            },
        }
    }