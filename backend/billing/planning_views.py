from django.db import transaction
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from .audit import record, notify, resolve_notice
from .batches import create_batch, approve_batch, batch_preview
from .models import InvoiceBatch, RecurringPlan, RecurringAmount, AuditEvent, BillingAlert
from .permissions import BillingAccess
from .serializers import BatchSerializer, RecurringPlanSerializer, RecurringAmountSerializer, AuditSerializer, AlertSerializer


class BatchViewSet(viewsets.ModelViewSet):
    queryset = InvoiceBatch.objects.all()
    serializer_class = BatchSerializer
    permission_classes = [BillingAccess]
    http_method_names = ["get", "post", "head", "options"]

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
