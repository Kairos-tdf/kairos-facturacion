from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from billing.mailing import deliver_invoice
from billing.models import Invoice, InvoiceEmail


class Command(BaseCommand):
    help = "Envía un PDF autorizado a EMAIL_TEST_RECIPIENT. No emite otra factura."

    def add_arguments(self, parser):
        parser.add_argument("--invoice", type=int, required=True)
        parser.add_argument("--send", action="store_true")

    def handle(self, *args, **options):
        if not options["send"] or not settings.EMAIL_ENABLED or not settings.EMAIL_TEST_RECIPIENT:
            raise CommandError("Se requieren --send, EMAIL_ENABLED=true y EMAIL_TEST_RECIPIENT.")
        invoice = Invoice.objects.get(pk=options["invoice"])
        if invoice.status != "authorized":
            raise CommandError("La factura debe estar autorizada.")
        previous = InvoiceEmail.objects.filter(invoice=invoice).first()
        if previous and previous.recipient != settings.EMAIL_TEST_RECIPIENT:
            raise CommandError("El destinatario guardado no coincide con la cuenta de pruebas.")
        deliver_invoice(invoice.pk)
        delivery = InvoiceEmail.objects.get(invoice=invoice)
        if delivery.status != "sent":
            raise CommandError(f"Estado del correo: {delivery.status}. {delivery.last_error}")
        self.stdout.write(self.style.SUCCESS(
            f"SMTP aceptó el correo para {delivery.recipient}. Factura interna {invoice.pk}. Message-ID: {delivery.message_id}"))
        self.stdout.write("El estado sent indica aceptación SMTP, no confirma lectura ni recepción en bandeja. No se llamó a ARCA.")
