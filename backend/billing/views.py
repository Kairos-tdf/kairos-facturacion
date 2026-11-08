from django.db import IntegrityError, transaction
from django.db.models import Q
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

    @action(detail=False, methods=["get"], url_path="csv-format")
    def csv_format(self, request):
        from .csv_formats import format_guide
        return Response(format_guide("clients"))

    @action(detail=False, methods=["get"], url_path="csv-template")
    def csv_template(self, request):
        from .csv_formats import format_guide, csv_download
        guide = format_guide("clients")
        return csv_download([field["key"] for field in guide["columns"]], guide["sample_rows"], "ejemplo-clientes.csv")

    @action(detail=False, methods=["get"], url_path="export-csv")
    def export_csv(self, request):
        from .csv_formats import csv_download
        from .csv_import import CLIENT_COLUMNS
        clients = self.get_queryset()
        search = request.query_params.get("search", "")
        if search:
            clients = clients.filter(Q(name__icontains=search) | Q(document_number__icontains=search) | Q(email__icontains=search))
        active = request.query_params.get("active")
        if active in ("true", "false"):
            clients = clients.filter(active=active == "true")
        rows = list(clients.values(*CLIENT_COLUMNS))
        for row in rows:
            row["active"] = "true" if row["active"] else "false"
        return csv_download(CLIENT_COLUMNS, rows, "clientes.csv")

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

    @action(detail=False, methods=["get"], url_path="export-csv")
    def export_csv(self, request):
        from rest_framework import serializers
        from .csv_formats import csv_download
        from .csv_import import INVOICE_COLUMNS, INVOICE_OPTIONAL_COLUMNS
        invoices = self.get_queryset()
        if request.query_params.get("client"):
            client_id = serializers.IntegerField(min_value=1).run_validation(request.query_params["client"])
            invoices = invoices.filter(client_id=client_id)
        if request.query_params.get("status"):
            invoices = invoices.filter(status=request.query_params["status"])
        if request.query_params.get("month"):
            import re
            month = request.query_params["month"]
            if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
                raise ValidationError("Mes esperado: YYYY-MM.")
            invoices = invoices.filter(issue_date__year=int(month[:4]), issue_date__month=int(month[5:]))
        search = request.query_params.get("search", "")
        if search:
            condition = Q(customer_snapshot__name__icontains=search) | Q(concept__icontains=search) | Q(cae__icontains=search) | Q(number__icontains=search)
            invoices = invoices.filter(condition)
        columns = INVOICE_COLUMNS + INVOICE_OPTIONAL_COLUMNS
        rows = [{**{key: getattr(invoice, key) for key in columns if key not in ("document_type", "document_number")}, "document_type": invoice.customer_snapshot.get("document_type", invoice.client.document_type), "document_number": invoice.customer_snapshot.get("document_number", invoice.client.document_number)} for invoice in invoices.select_related("client")]
        return csv_download(columns, rows, "facturas.csv")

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
