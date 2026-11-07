import json
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand
from billing.validation import issuer_data, missing_data


class Command(BaseCommand):
    help = "Informe de preparación: no conecta a producción ni cambia configuraciones."

    def add_arguments(self, parser):
        parser.add_argument("--json", action="store_true")

    def handle(self, *args, **options):
        # Reuse issuer validation with a complete synthetic receiver, without sending it anywhere.
        errors = missing_data(issuer_data(), {"name": "Control local", "address": "Control local", "email": "check@example.com", "document_number": "0", "vat_condition": 5})
        checks = {
            "production_activation_review": {"ok": False, "detail": "Adaptador bloqueado en homologación. Requiere revisión explícita de endpoints y punto de venta antes de activar producción."},
            "issuer_data": {"ok": not errors, "detail": errors},
            "https_redirect": {"ok": settings.SECURE_SSL_REDIRECT, "detail": "Requiere dominio y certificado TLS del despliegue."},
            "secure_cookies": {"ok": settings.SESSION_COOKIE_SECURE and settings.CSRF_COOKIE_SECURE},
            "allowed_hosts": {"ok": bool(settings.ALLOWED_HOSTS) and "*" not in settings.ALLOWED_HOSTS},
            "production_certificate": {"ok": Path("/run/secrets/arca-production.crt").is_file() and Path("/run/secrets/arca-production.key").is_file(), "detail": "Certificado de homologación no habilita producción."},
            "real_customer_email_blocked": {"ok": not settings.EMAIL_CUSTOMER_DELIVERY_ENABLED and bool(settings.EMAIL_TEST_RECIPIENT)},
        }
        result = {"ready": all(c["ok"] for c in checks.values()), "production_activated": False, "checks": checks}
        self.stdout.write(json.dumps(result, ensure_ascii=False, indent=2))
