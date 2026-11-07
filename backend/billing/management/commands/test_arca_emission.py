"""Deliberate, idempotent end-to-end test. Only ARCA homologation is allowed."""
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from billing.arca import ArcaClient, WSAA, WSFE
from billing.domain import matches_authorized
from billing.documents import invoice_filename
from billing.models import Client, Invoice
from billing.pdf import invoice_pdf
from billing.serializers import ClientSerializer, InvoiceSerializer
from billing.services import process_invoice


class Command(BaseCommand):
    help = "Emite UNA factura B exenta de $100 en homologación, consulta su CAE y genera PDF. No envía mails."

    def add_arguments(self, parser):
        parser.add_argument("--emit", action="store_true", help="Habilita explícitamente la emisión en homologación")
        parser.add_argument("--email", required=True, help="Email del cliente de pruebas; no se envían mensajes")

    def handle(self, *args, **options):
        if not options["emit"]:
            raise CommandError("Agregar --emit para ejecutar deliberadamente esta prueba de homologación.")
        expected_hosts = ((WSAA, "wsaahomo.afip.gov.ar"), (WSFE, "wswhomo.afip.gov.ar"))
        if any(urlsplit(url).scheme != "https" or urlsplit(url).hostname != host for url, host in expected_hosts):
            raise CommandError("Se bloqueó la prueba: los endpoints no son de homologación.")
        client = ArcaClient.from_environment()
        if urlsplit(client.service._binding_options["address"]).hostname != "wswhomo.afip.gov.ar":
            raise CommandError("El WSDL no apunta al host de homologación esperado.")
        # Read-only check before creating work that Beat could pick up.
        client.last_number(settings.ARCA_POINT_OF_SALE, 6)
        external_id = "kairos-exento-homologacion-v1"
        invoice = Invoice.objects.filter(source="sandbox", external_id=external_id).first()
        if invoice is None:
            with transaction.atomic():
                customer, created = Client.objects.get_or_create(document_type=99, document_number="0", defaults={
                    "name": "Cliente de Prueba Kairos", "vat_condition": 5,
                    "address": "Calle de Prueba 123", "email": options["email"], "active": True})
                if not created and (customer.name != "Cliente de Prueba Kairos" or customer.email != options["email"]):
                    raise CommandError("Ya existe un cliente sin identificar diferente; no se modifica automáticamente.")
                validator = ClientSerializer(data={"name": customer.name, "document_type": 99,
                    "document_number": "0", "vat_condition": 5, "address": customer.address,
                    "email": options["email"], "active": True}, instance=customer)
                validator.is_valid(raise_exception=True)
                user, new_user = get_user_model().objects.get_or_create(username="sandbox-test", defaults={"is_active": False})
                if new_user:
                    user.set_unusable_password()
                    user.save(update_fields=["password"])
                scheduled = timezone.now()
                date = timezone.localtime(scheduled).date()
                serializer = InvoiceSerializer(data={"client": customer.pk, "concept": "Servicio de prueba - homologación",
                    "period": date.strftime("%Y-%m"), "invoice_type": 6, "net_amount": "100.00",
                    "vat_treatment": "exempt", "issue_date": date, "service_from": date.replace(day=1),
                    "service_to": date, "due_date": date + timedelta(days=7), "scheduled_at": scheduled,
                    "source": "sandbox", "external_id": external_id})
                serializer.is_valid(raise_exception=True)
                invoice = serializer.save(created_by=user)
                # Synthetic document labels for this sandbox fixture, never production issuer setup.
                invoice.issuer_snapshot.update(name="Kairos - Emisor de prueba", address="Domicilio de prueba - homologación",
                                               iibb="No aplica - prueba", start_date="No aplica - prueba")
                invoice.save(update_fields=["issuer_snapshot"])
        process_invoice(invoice.pk, client=client)
        invoice.refresh_from_db()
        if invoice.status != "authorized":
            raise CommandError(f"Prueba detenida. Factura interna {invoice.pk}: {invoice.status}. {invoice.last_error}")
        remote = client.consult(invoice.point_of_sale, invoice.invoice_type, invoice.number)
        if not remote or not matches_authorized(invoice.request_payload, remote) or remote["CodAutorizacion"] != invoice.cae:
            raise CommandError("La consulta independiente no coincide con el comprobante; no se generó el PDF.")
        destination = Path(settings.MEDIA_ROOT) / "homologacion"
        destination.mkdir(parents=True, exist_ok=True)
        path = destination / invoice_filename(invoice)
        path.write_bytes(invoice_pdf(invoice))
        self.stdout.write(self.style.SUCCESS(
            f"HOMOLOGACIÓN OK | ID {invoice.pk} | B {invoice.point_of_sale:05}-{invoice.number:08} | "
            f"Exento | Total ARS 100.00 | CAE {invoice.cae} | Vence {invoice.cae_expiry}"))
        self.stdout.write(f"Consulta independiente: coincide. PDF: {path}. No se enviaron correos.")
