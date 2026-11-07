from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from billing.arca import ArcaClient


class Command(BaseCommand):
    help = "Consulta un comprobante en homologación, sin emitir."

    def add_arguments(self, parser):
        parser.add_argument("--type", type=int, choices=[1, 6], required=True)
        parser.add_argument("--number", type=int, required=True)

    def handle(self, *args, **options):
        if options["number"] <= 0:
            raise CommandError("El número debe ser positivo.")
        try:
            result = ArcaClient.from_environment().consult(settings.ARCA_POINT_OF_SALE, options["type"], options["number"])
        except Exception:
            raise CommandError("Consulta no disponible. Ver docs/HOMOLOGACION.md.") from None
        if result is None:
            self.stdout.write("El comprobante no existe en homologación.")
        else:
            self.stdout.write(f"Resultado: {result['Resultado']}; CAE: {result['CodAutorizacion']}; vencimiento: {result['FchVto']}")
