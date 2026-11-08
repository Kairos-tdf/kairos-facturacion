from django.db import transaction
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from .audit import record, notify, resolve_notice
from .batches import create_batch, approve_batch, batch_preview
from .models import InvoiceBatch, RecurringPlan, RecurringAmount, AuditEvent, BillingAlert, EmailTemplate
from .permissions import BillingAccess
from .serializers import BatchSerializer, RecurringPlanSerializer, RecurringAmountSerializer, AuditSerializer, AlertSerializer, EmailTemplateSerializer


class BatchViewSet(viewsets.ModelViewSet):
    queryset = InvoiceBatch.objects.all()
    serializer_class = BatchSerializer
    permission_classes = [BillingAccess]
    http_method_names = ["get", "post", "head", "options"]

    @action(detail=False, methods=["get"], url_path="csv-format")
    def csv_format(self, request):
        from .csv_formats import format_guide
        return Response(format_guide("invoices"))

    @action(detail=False, methods=["get"], url_path="csv-template")
    def csv_template(self, request):
        from .csv_formats import format_guide, csv_download
        guide = format_guide("invoices")
        return csv_download([field["key"] for field in guide["columns"]], guide["sample_rows"], "ejemplo-facturas-limpieza.csv")

    @action(detail=False, methods=["post"], url_path="import-csv")
    def import_csv(self, request):
        from django.utils import timezone
        from rest_framework import serializers
        from .csv_import import read_csv, INVOICE_COLUMNS, INVOICE_OPTIONAL_COLUMNS
        from .models import Client
        from .batches import normalized_items
        scheduled = serializers.DateTimeField().run_validation(request.data.get("scheduled_at"))
        name = serializers.CharField(max_length=160).run_validation(request.data.get("name"))
        if scheduled <= timezone.now():
            raise ValidationError("Elegir una fecha y hora futuras para el lote.")
        items = []
        for index, row in enumerate(read_csv(request.FILES.get("file"), INVOICE_COLUMNS, optional_columns=INVOICE_OPTIONAL_COLUMNS), 2):
            try:
                customer = Client.objects.get(document_type=int(row.pop("document_type")), document_number=row.pop("document_number"), active=True)
            except (ValueError, Client.DoesNotExist):
                raise ValidationError(f"Fila {index}: no existe un cliente activo con ese documento.") from None
            for field in ("hours", "hourly_rate"):
                if field in row and not row[field]:
                    row[field] = None
            items.append({**row, "client": customer.pk, "issue_date": timezone.localtime(scheduled).date().isoformat()})
        items = normalized_items(items, scheduled)
        from .messages import validate_content
        subject, body = request.data.get("email_subject", ""), request.data.get("email_body", "")
        validate_content(subject, body)
        items = [{**item, "email_subject": subject, "email_body": body} for item in items]
        if request.query_params.get("preview") == "true":
            from .domain import calculate_amounts
            return Response({"count": len(items), "items": items, "total": str(sum(calculate_amounts(i["net_amount"], i.get("vat_treatment", "exempt"))["total"] for i in items))})
        batch = create_batch(name, scheduled, items, request.user)
        return Response(self.get_serializer(batch).data, status=201)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            batch = create_batch(data["name"], data["scheduled_at"], data["items"], request.user)
        except ValidationError as error:
            notify(f"batch-data:{request.user.pk}", "No se creó el lote: " + str(error.detail)[:400])
            raise
        resolve_notice(f"batch-data:{request.user.pk}")
        return Response(self.get_serializer(batch).data, status=201)

    @action(detail=True, methods=["get"])
    def preview(self, request, pk=None):
        return Response(batch_preview(self.get_object()))

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        batch = approve_batch(self.get_object().pk, request.user)
        return Response(self.get_serializer(batch).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        from .operations import cancel
        from .operations import reason
        reason(request.data)
        with transaction.atomic():
            batch = InvoiceBatch.objects.select_for_update().get(pk=self.get_object().pk)
            if batch.invoices.filter(number__isnull=False).exists():
                raise ValidationError("El lote ya tiene números reservados; revisar cada factura por separado.")
            for invoice in batch.invoices.order_by("id"):
                cancel(invoice.pk, request.user, request.data)
            batch.status = "cancelled"
            batch.save()
            record(request.user, "batch.cancelled", batch, {"reason": request.data["reason"]})
        return Response(self.get_serializer(batch).data)


class RecurringPlanViewSet(viewsets.ModelViewSet):
    queryset = RecurringPlan.objects.all()
    serializer_class = RecurringPlanSerializer
    permission_classes = [BillingAccess]
    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def perform_create(self, serializer):
        plan = serializer.save(created_by=self.request.user)
        record(self.request.user, "recurring.created", plan)

    def perform_update(self, serializer):
        plan = serializer.save()
        record(self.request.user, "recurring.updated", plan, {"active": plan.active, "next_run_at": plan.next_run_at})

    @action(detail=True, methods=["get", "post"])
    def amounts(self, request, pk=None):
        plan = self.get_object()
        if request.method == "GET":
            return Response(RecurringAmountSerializer(plan.amounts.all(), many=True).data)
        serializer = RecurringAmountSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if plan.runs.filter(period=data["period"], status="generated").exists():
            raise ValidationError("Ese período ya fue generado. No se modifica su importe.")
        amount, _ = RecurringAmount.objects.update_or_create(plan=plan, period=data["period"], defaults={
            "net_amount": data["net_amount"], "approved_by": request.user})
        record(request.user, "recurring.amount_approved", plan, {"period": amount.period, "net_amount": amount.net_amount})
        return Response(RecurringAmountSerializer(amount).data, status=201)

    @action(detail=True, methods=["get"])
    def runs(self, request, pk=None):
        return Response(list(self.get_object().runs.values("id", "period", "status", "batch_id", "last_error")))


class AuditViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditEvent.objects.all()
    serializer_class = AuditSerializer
    permission_classes = [BillingAccess]


class AlertViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = BillingAlert.objects.filter(resolved=False)
    serializer_class = AlertSerializer
    permission_classes = [BillingAccess]


class EmailTemplateViewSet(viewsets.ModelViewSet):
    queryset = EmailTemplate.objects.all()
    serializer_class = EmailTemplateSerializer
    permission_classes = [BillingAccess]
    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def perform_create(self, serializer):
        template = serializer.save(created_by=self.request.user)
        record(self.request.user, "email_template.created", template)

    def perform_update(self, serializer):
        template = serializer.save()
        record(self.request.user, "email_template.updated", template)

    @action(detail=False, methods=["post"])
    def preview(self, request):
        from .messages import render_content
        from rest_framework import serializers
        subject = serializers.CharField(max_length=180, allow_blank=True).run_validation(request.data.get("subject", ""))
        body = serializers.CharField(max_length=10000, allow_blank=True).run_validation(request.data.get("body", ""))
        return Response(render_content(subject, body, {"cliente": "Cliente de ejemplo", "periodo": "2026-11", "total": "ARS 121,00", "numero": "A 00001-00000001", "vencimiento": "10/12/2026", "concepto": "Servicios"}))
