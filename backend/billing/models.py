from django.db import models
from django.db.models import Q
from .domain import VAT_CHOICES
from datetime import time


class Client(models.Model):
    name = models.CharField(max_length=160)
    document_type = models.PositiveSmallIntegerField(choices=[(80, "CUIT"), (96, "DNI"), (99, "Consumidor final sin identificar")])
    document_number = models.CharField(max_length=11)
    vat_condition = models.PositiveSmallIntegerField()
    address = models.CharField(max_length=240)
    email = models.EmailField()
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["document_type", "document_number"], name="unique_client_document")]

    def __str__(self):
        return self.name


class FiscalSequence(models.Model):
    """Row lock serializes all emissions for this point/type across workers."""
    point_of_sale = models.PositiveIntegerField()
    invoice_type = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["point_of_sale", "invoice_type"], name="unique_sequence")]


class Invoice(models.Model):
    service_location = models.CharField(max_length=240, blank=True)
    contract_reference = models.CharField(max_length=100, blank=True)
    payment_terms = models.CharField(max_length=120, blank=True)
    email_subject = models.CharField(max_length=180, blank=True)
    email_body = models.TextField(blank=True)
    batch = models.ForeignKey("InvoiceBatch", null=True, blank=True, on_delete=models.PROTECT, related_name="invoices")
    client = models.ForeignKey(Client, on_delete=models.PROTECT)
    customer_snapshot = models.JSONField(default=dict)
    issuer_snapshot = models.JSONField(default=dict)
    source = models.CharField(max_length=40, default="manual")
    external_id = models.CharField(max_length=100, blank=True)
    concept = models.CharField(max_length=200)
    period = models.CharField(max_length=7)  # YYYY-MM
    invoice_type = models.PositiveSmallIntegerField(choices=[(1, "A"), (6, "B")])
    point_of_sale = models.PositiveIntegerField()
    net_amount = models.DecimalField(max_digits=14, decimal_places=2)
    vat_treatment = models.CharField(max_length=16, choices=VAT_CHOICES, default="exempt")
    hours = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    hourly_rate = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    issue_date = models.DateField()
    service_from = models.DateField()
    service_to = models.DateField()
    due_date = models.DateField()
    scheduled_at = models.DateTimeField()
    status = models.CharField(max_length=16, default="pending", choices=[
        (s, s) for s in ["pending", "processing", "authorized", "rejected", "uncertain", "blocked", "cancelled"]])
    number = models.PositiveIntegerField(null=True)
    request_payload = models.JSONField(default=dict)
    cae = models.CharField(max_length=20, blank=True)
    cae_expiry = models.CharField(max_length=8, blank=True)
    observations = models.JSONField(default=dict)
    last_error = models.CharField(max_length=250, blank=True)
    attempts = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey("auth.User", on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["client", "concept", "period"], condition=~Q(status="cancelled"), name="unique_billable_period"),
            models.UniqueConstraint(fields=["source", "external_id"], condition=~Q(external_id=""), name="unique_external_origin"),
            models.UniqueConstraint(fields=["point_of_sale", "invoice_type", "number"], condition=Q(number__isnull=False) & ~Q(status="cancelled"), name="unique_fiscal_number"),
            models.CheckConstraint(condition=Q(net_amount__gt=0), name="positive_net_amount")]
        ordering = ["-created_at"]
        permissions = [("operate_billing", "Programar y operar facturación"), ("review_billing", "Resolver errores y autorizar reenvíos")]


class InvoiceArchive(models.Model):
    """Archiving has its own lifecycle; it cannot trigger fiscal emission."""
    invoice = models.OneToOneField(Invoice, on_delete=models.PROTECT, related_name="archive")
    folder_id = models.CharField(max_length=200)
    filename = models.CharField(max_length=200)
    drive_file_id = models.CharField(max_length=200, blank=True)
    drive_url = models.URLField(blank=True, max_length=500)
    status = models.CharField(max_length=20, default="pending", choices=[
        (s, s) for s in ["pending", "not_configured", "uploaded", "error"]])
    last_error = models.CharField(max_length=250, blank=True)
    attempts = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)


class InvoiceEmail(models.Model):
    """One initial delivery per invoice, with a frozen recipient and Message-ID."""
    invoice = models.OneToOneField(Invoice, on_delete=models.PROTECT, related_name="delivery")
    recipient = models.EmailField()
    sender = models.EmailField()
    message_id = models.CharField(max_length=254)
    status = models.CharField(max_length=20, default="pending", choices=[
        (s, s) for s in ["pending", "not_configured", "sending", "sent", "error", "uncertain"]])
    attempts = models.PositiveIntegerField(default=0)
    next_attempt_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=250, blank=True)
    updated_at = models.DateTimeField(auto_now=True)


class InvoiceBatch(models.Model):
    name = models.CharField(max_length=160)
    scheduled_at = models.DateTimeField()
    items = models.JSONField(default=list)
    status = models.CharField(max_length=16, default="draft", choices=[("draft", "Borrador"), ("approved", "Aprobado"), ("cancelled", "Cancelado")])
    created_by = models.ForeignKey("auth.User", on_delete=models.PROTECT, related_name="billing_batches")
    approved_by = models.ForeignKey("auth.User", null=True, on_delete=models.PROTECT, related_name="approved_billing_batches")
    approved_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class RecurringPlan(models.Model):
    service_location = models.CharField(max_length=240, blank=True)
    contract_reference = models.CharField(max_length=100, blank=True)
    payment_terms = models.CharField(max_length=120, blank=True)
    email_subject = models.CharField(max_length=180, blank=True)
    email_body = models.TextField(blank=True)
    name = models.CharField(max_length=160)
    client = models.ForeignKey(Client, on_delete=models.PROTECT)
    concept = models.CharField(max_length=200)
    invoice_type = models.PositiveSmallIntegerField(choices=[(1, "A"), (6, "B")])
    vat_treatment = models.CharField(max_length=16, choices=VAT_CHOICES, default="exempt")
    amount_mode = models.CharField(max_length=10, choices=[("fixed", "Fijo"), ("variable", "Variable")], default="fixed")
    fixed_net_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    billing_day = models.PositiveSmallIntegerField(default=1)
    billing_time = models.TimeField(default=time(9, 0))
    period_offset = models.SmallIntegerField(default=-1, choices=[(-1, "Mes anterior"), (0, "Mes actual")])
    due_days = models.PositiveSmallIntegerField(default=10)
    next_run_at = models.DateTimeField()
    active = models.BooleanField(default=False)
    last_error = models.CharField(max_length=250, blank=True)
    created_by = models.ForeignKey("auth.User", on_delete=models.PROTECT)

    class Meta:
        ordering = ["id"]


class RecurringAmount(models.Model):
    plan = models.ForeignKey(RecurringPlan, on_delete=models.PROTECT, related_name="amounts")
    period = models.CharField(max_length=7)
    net_amount = models.DecimalField(max_digits=14, decimal_places=2)
    approved_by = models.ForeignKey("auth.User", on_delete=models.PROTECT)
    approved_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["plan", "period"], name="unique_recurring_amount"),
                       models.CheckConstraint(condition=Q(net_amount__gt=0), name="positive_recurring_amount")]


class RecurringRun(models.Model):
    plan = models.ForeignKey(RecurringPlan, on_delete=models.PROTECT, related_name="runs")
    period = models.CharField(max_length=7)
    status = models.CharField(max_length=20, default="waiting", choices=[("waiting", "Falta importe"), ("generated", "Generado"), ("blocked", "Revisión")])
    batch = models.OneToOneField(InvoiceBatch, null=True, on_delete=models.PROTECT)
    last_error = models.CharField(max_length=250, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["plan", "period"], name="unique_recurring_run")]


class AuditEvent(models.Model):
    actor = models.ForeignKey("auth.User", null=True, on_delete=models.PROTECT)
    action = models.CharField(max_length=60)
    object_type = models.CharField(max_length=40)
    object_id = models.PositiveBigIntegerField()
    details = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class BillingAlert(models.Model):
    key = models.CharField(max_length=160, unique=True)
    message = models.CharField(max_length=500)
    resolved = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]


class EmailTemplate(models.Model):
    name = models.CharField(max_length=120, unique=True)
    subject = models.CharField(max_length=180)
    body = models.TextField()
    active = models.BooleanField(default=True)
    created_by = models.ForeignKey("auth.User", on_delete=models.PROTECT)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]


class AuthRateBucket(models.Model):
    key = models.CharField(max_length=64, unique=True)
    window_start = models.DateTimeField()
    attempts = models.PositiveIntegerField(default=0)
