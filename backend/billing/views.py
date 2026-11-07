import csv
import io
from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from .models import Client, Invoice
from .serializers import ClientSerializer, InvoiceSerializer
from .tasks import emit_invoice, store_invoice, send_invoice_email
from .documents import invoice_filename
from .permissions import BillingAccess
from .audit import record, notify


class ClientViewSet(viewsets.ModelViewSet):
    permission_classes = [BillingAccess]
    queryset = Client.objects.all().order_by("id")
    serializer_class = ClientSerializer
    http_method_names = ["get", "post", "put", "head", "options"]

    @action(detail=False, methods=["post"], url_path="import-csv")
    def import_csv(self, request):
        file = request.FILES.get("file")
        if not file or file.size > 2_000_000:
            raise ValidationError("Adjuntar CSV UTF-8 de hasta 2 MB en el campo file.")
        try:
            reader = csv.DictReader(io.StringIO(file.read().decode("utf-8-sig")))
            rows = list(reader)
        except (UnicodeError, csv.Error):
            raise ValidationError("Archivo CSV inválido; usar UTF-8 y separador coma.")
        expected = {"name", "document_type", "document_number", "vat_condition", "address", "email", "active"}
        if set(reader.fieldnames or []) != expected or not rows or len(rows) > 5000:
            raise ValidationError("Encabezados o cantidad inválidos. Ver examples/clientes.csv (máximo 5000 filas).")
        # All or nothing: a duplicate or invalid row rolls back the entire import.
        with transaction.atomic():
            for index, row in enumerate(rows, start=2):
                serializer = self.get_serializer(data=row)
                if not serializer.is_valid():
                    raise ValidationError({"row": index, "errors": serializer.errors})
                serializer.save()
        return Response({"imported": len(rows)}, status=201)


class InvoiceViewSet(viewsets.ModelViewSet):
    permission_classes = [BillingAccess]
    queryset = Invoice.objects.select_related("archive", "delivery").all()
    serializer_class = InvoiceSerializer
    http_method_names = ["get", "post", "head", "options"]

    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                serializer.save(created_by=self.request.user)
                record(self.request.user, "invoice.created", serializer.instance)
        except IntegrityError:
            raise ValidationError("Factura duplicada o datos incompatibles con las restricciones de facturación.") from None
        # Beat picks it up after the database commit, even if RabbitMQ is temporarily down.

    @action(detail=True, methods=["post"])
    def retry(self, request, pk=None):
        invoice = self.get_object()
        if invoice.status not in ["pending", "processing", "uncertain"]:
            raise ValidationError("Sólo se reintentan pendientes o inciertas. Rechazos/bloqueos requieren revisión.")
        if invoice.scheduled_at > timezone.now():
            raise ValidationError("Todavía no llegó la fecha programada.")
        emit_invoice.delay(invoice.pk)
        return Response({"queued": True}, status=202)

    @action(detail=True, methods=["post"])
    def correct(self, request, pk=None):
        from .operations import correct
        invoice = correct(self.get_object().pk, request.user, request.data)
        return Response(self.get_serializer(invoice).data)

    @action(detail=True, methods=["post"])
    def reconcile(self, request, pk=None):
        from .operations import reconcile
        invoice = reconcile(self.get_object().pk, request.user, request.data)
        return Response(self.get_serializer(invoice).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        from .operations import cancel
        invoice = cancel(self.get_object().pk, request.user, request.data)
        return Response(self.get_serializer(invoice).data)

    @action(detail=True, methods=["post"], url_path="resolve-email")
    def resolve_email(self, request, pk=None):
        from .operations import resolve_email
        delivery = resolve_email(self.get_object().pk, request.user, request.data)
        return Response({"email_status": delivery.status})

    @action(detail=True, methods=["post"], url_path="archive")
    def archive(self, request, pk=None):
        invoice = self.get_object()
        if invoice.status != "authorized":
            raise ValidationError("Sólo se archivan comprobantes autorizados.")
        store_invoice.delay(invoice.pk)
        return Response({"queued": True}, status=202)

    @action(detail=True, methods=["post"], url_path="email")
    def email(self, request, pk=None):
        from django.conf import settings
        invoice = self.get_object()
        if not settings.EMAIL_ENABLED or invoice.status != "authorized":
            raise ValidationError("Habilitar correo y utilizar un comprobante autorizado.")
        delivery = getattr(invoice, "delivery", None)
        if delivery and delivery.status in ("sending", "uncertain"):
            raise ValidationError("El envío necesita confirmación; revisar Enviados antes de reenviar.")
        if delivery and delivery.status == "sent":
            return Response({"status": "sent", "detail": "Este comprobante ya fue enviado."})
        send_invoice_email.delay(invoice.pk)
        return Response({"queued": True}, status=202)

    @action(detail=True, methods=["get"])
    def pdf(self, request, pk=None):
        invoice = self.get_object()
        if invoice.status != "authorized":
            raise ValidationError("El PDF requiere un comprobante autorizado.")
        from .pdf import invoice_pdf
        response = HttpResponse(invoice_pdf(invoice), content_type="application/pdf")
        from urllib.parse import quote
        response["Content-Disposition"] = "attachment; filename*=UTF-8''" + quote(invoice_filename(invoice))
        return response
