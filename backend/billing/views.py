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

    def perform_create(self, serializer):
        client = serializer.save()
        record(self.request.user, "client.created", client)

    def perform_update(self, serializer):
        previous = self.get_serializer(serializer.instance).data
        client = serializer.save()
        record(self.request.user, "client.updated", client, {"before": previous, "after": self.get_serializer(client).data})

    @action(detail=False, methods=["post"], url_path="import-csv")
    def import_csv(self, request):
        from .csv_import import read_csv, CLIENT_COLUMNS
        rows = read_csv(request.FILES.get("file"), CLIENT_COLUMNS, limit=5000)
        preview = request.query_params.get("preview") == "true"
        seen = set()
        # All or nothing: a duplicate or invalid row rolls back the entire import.
        with transaction.atomic():
            for index, row in enumerate(rows, start=2):
                serializer = self.get_serializer(data=row)
                if not serializer.is_valid():
                    raise ValidationError({"row": index, "errors": serializer.errors})
                key = (serializer.validated_data["document_type"], serializer.validated_data["document_number"])
                if key in seen:
                    raise ValidationError(f"Fila {index}: documento repetido dentro del archivo.")
                seen.add(key)
                if not preview:
                    serializer.save()
            if not preview:
                record(request.user, "clients.imported", request.user, {"count": len(rows)})
        if preview:
            return Response({"count": len(rows), "items": rows})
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
