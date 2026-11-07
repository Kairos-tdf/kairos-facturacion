from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from billing.arca import ArcaClient


class Command(BaseCommand):
    help = "Prueba autenticación y consulta en homologación. NO emite comprobantes."

    def handle(self, *args, **options):
        try:
            client = ArcaClient.from_environment()
            number = client.last_number(settings.ARCA_POINT_OF_SALE, 6)
        except Exception as error:
            raise CommandError("No se completó la prueba. Revisar credenciales, permisos y conectividad; ver docs/HOMOLOGACION.md.") from None
        self.stdout.write(self.style.SUCCESS(f"Homologación OK. Último comprobante B: {number}"))
