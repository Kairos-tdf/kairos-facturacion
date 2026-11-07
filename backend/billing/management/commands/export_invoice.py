from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from billing.documents import invoice_filename
from billing.models import Invoice
from billing.pdf import invoice_pdf


class Command(BaseCommand):
    help = "Regenera el PDF de una factura existente, sin emitir ni consultar ARCA."

    def add_arguments(self, parser):
        parser.add_argument("--invoice", type=int, required=True)

    def handle(self, *args, **options):
        invoice = Invoice.objects.get(pk=options["invoice"])
        if invoice.status != "authorized":
            raise CommandError("La factura debe estar autorizada.")
        directory = Path(settings.MEDIA_ROOT) / "exports"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / invoice_filename(invoice)
        path.write_bytes(invoice_pdf(invoice))
        self.stdout.write(f"PDF guardado: {path}. No se llamó a ARCA.")
