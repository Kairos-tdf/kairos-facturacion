from datetime import timedelta
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from billing.models import Client, InvoiceBatch
from billing.batches import create_batch, approve_batch
from billing.arca import WSAA, WSFE


class Command(BaseCommand):
    help = "Programa una única prueba A/B IVA21 en homologación mediante Beat."

    def add_arguments(self, parser):
        parser.add_argument("--schedule", action="store_true")

    def handle(self, *args, **options):
        if not options["schedule"] or settings.EMAIL_TEST_RECIPIENT != "eliaslipovetzky23@gmail.com" or "wsaahomo.afip.gov.ar" not in WSAA or "wswhomo.afip.gov.ar" not in WSFE:
            raise CommandError("Requiere --schedule y destinatario exclusivo de pruebas.")
        name = "Prueba circuito homologación A y B IVA21 v1"
        existing = InvoiceBatch.objects.filter(name=name).first()
        if existing:
            self.stdout.write(f"Prueba ya preparada: lote {existing.pk}; no se crean duplicados.")
            return
        actor = get_user_model().objects.get(username="kairos-admin")
        a, _ = Client.objects.get_or_create(document_type=80, document_number="30599628653", defaults={
            "name": "YEHUIN S A - PRUEBA HOMOLOGACION", "vat_condition": 1,
            "address": "Rivadavia 730 - Rio Grande, Tierra del Fuego", "email": settings.EMAIL_TEST_RECIPIENT})
        b = Client.objects.get(document_type=99, document_number="0")
        now = timezone.now() + timedelta(seconds=30)
        today = timezone.localdate(now)
        items = [{"client": client.pk, "concept": f"PRUEBA HOMOLOGACION {label} IVA21",
            "period": today.strftime("%Y-%m"), "invoice_type": kind, "point_of_sale": 1,
            "net_amount": "100.00", "vat_treatment": "vat_21", "issue_date": today.isoformat(),
            "service_from": today.replace(day=1).isoformat(), "service_to": today.isoformat(),
            "due_date": (today + timedelta(days=10)).isoformat()} for client, kind, label in [(a, 1, "A"), (b, 6, "B")]]
        batch = create_batch(name, now, items, actor)
        approve_batch(batch.pk, actor)
        self.stdout.write(f"Lote {batch.pk} aprobado; facturas {list(batch.invoices.values_list('pk', flat=True))}. Ejecución por Beat.")
