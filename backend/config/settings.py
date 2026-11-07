import os
from pathlib import Path
from urllib.parse import quote

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
DEBUG = False
ALLOWED_HOSTS = os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,backend").split(",")
CSRF_TRUSTED_ORIGINS = os.getenv("DJANGO_CSRF_TRUSTED_ORIGINS", "http://localhost:8080").split(",")
CSRF_FAILURE_VIEW = "billing.auth_views.csrf_failure"
INSTALLED_APPS = ["django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
                  "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
                  "rest_framework", "billing"]
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware", "whitenoise.middleware.WhiteNoiseMiddleware", "django.contrib.sessions.middleware.SessionMiddleware",
              "django.middleware.common.CommonMiddleware", "django.middleware.csrf.CsrfViewMiddleware",
              "django.contrib.auth.middleware.AuthenticationMiddleware", "django.contrib.messages.middleware.MessageMiddleware"]
ROOT_URLCONF = "config.urls"
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "DIRS": [], "APP_DIRS": True,
              "OPTIONS": {"context_processors": ["django.template.context_processors.request",
              "django.contrib.auth.context_processors.auth", "django.contrib.messages.context_processors.messages"]}}]
DATABASES = {"default": {"ENGINE": "django.db.backends.postgresql", "HOST": "db", "PORT": 5432,
              "NAME": os.getenv("POSTGRES_DB", "kairos"), "USER": os.getenv("POSTGRES_USER", "kairos"),
              "PASSWORD": os.environ["POSTGRES_PASSWORD"]}}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
TIME_ZONE = "America/Argentina/Buenos_Aires"
LANGUAGE_CODE = "es-ar"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_ROOT = BASE_DIR / "media"
REST_FRAMEWORK = {"DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
                  "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
                  "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination", "PAGE_SIZE": 100}
CELERY_BROKER_URL = "amqp://{}:{}@rabbitmq:5672//".format(
    quote(os.environ["RABBITMQ_USER"], safe=""), quote(os.environ["RABBITMQ_PASSWORD"], safe=""))
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_REJECT_ON_WORKER_LOST = True
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_TASK_IGNORE_RESULT = True
# RabbitMQ 4.3 rejects transient non-exclusive queues. Control/event queues
# are connection-scoped; actual task queues retain their durable defaults.
CELERY_CONTROL_QUEUE_EXCLUSIVE = True
CELERY_EVENT_QUEUE_EXCLUSIVE = True
CELERY_BEAT_SCHEDULE = {"dispatch-pending-invoices": {"task": "billing.tasks.dispatch_due", "schedule": 60.0}}
CELERY_TIMEZONE = TIME_ZONE
ARCA_CUIT = os.getenv("ARCA_CUIT", "")
ARCA_CERT = os.getenv("ARCA_CERT", "/run/secrets/arca.crt")
ARCA_KEY = os.getenv("ARCA_KEY", "/run/secrets/arca.key")
ARCA_POINT_OF_SALE = int(os.getenv("ARCA_POINT_OF_SALE", "1"))
DRIVE_FOLDER_ID = os.getenv("DRIVE_FOLDER_ID", "")
DRIVE_CREDENTIALS_FILE = os.getenv("DRIVE_CREDENTIALS_FILE", "/run/secrets/drive-oauth.json")
EMAIL_ENABLED = os.getenv("EMAIL_ENABLED", "false").lower() == "true"
EMAIL_HOST = os.getenv("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_PASSWORD_FILE = os.getenv("EMAIL_PASSWORD_FILE", "/run/secrets/smtp-password.txt")
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", EMAIL_HOST_USER)
EMAIL_TEST_RECIPIENT = os.getenv("EMAIL_TEST_RECIPIENT", "")
EMAIL_TIMEOUT = 30
EMAIL_MAX_ATTEMPTS = 3
# Remains false: the user explicitly excluded sending to real customers.
EMAIL_CUSTOMER_DELIVERY_ENABLED = False
ISSUER_NAME = os.getenv("ISSUER_NAME", "")
ISSUER_ADDRESS = os.getenv("ISSUER_ADDRESS", "")
ISSUER_IVA = os.getenv("ISSUER_IVA", "")
ISSUER_IIBB = os.getenv("ISSUER_IIBB", "")
ISSUER_START_DATE = os.getenv("ISSUER_START_DATE", "")
SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"
CSRF_COOKIE_SECURE = os.getenv("CSRF_COOKIE_SECURE", "false").lower() == "true"
SECURE_SSL_REDIRECT = os.getenv("SECURE_SSL_REDIRECT", "false").lower() == "true"
SECURE_HSTS_SECONDS = int(os.getenv("SECURE_HSTS_SECONDS", "0"))
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
MIDDLEWARE.append("django.middleware.clickjacking.XFrameOptionsMiddleware")
