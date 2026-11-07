from celery import shared_task
from django.utils import timezone
from .models import Invoice, InvoiceArchive, InvoiceEmail
from .services import process_invoice


@shared_task
def emit_invoice(invoice_id):
    process_invoice(invoice_id)


@shared_task
def store_invoice(invoice_id):
    from .archiving import archive_invoice
    archive_invoice(invoice_id)


@shared_task
def send_invoice_email(invoice_id):
    from .mailing import deliver_invoice
    deliver_invoice(invoice_id)


@shared_task
def dispatch_due():
    from .recurring import generate_due_plans
    generate_due_plans()
    # PostgreSQL is the durable source of pending work. Duplicate deliveries are safe.
    ids = Invoice.objects.filter(status__in=["pending", "processing", "uncertain"],
                                 scheduled_at__lte=timezone.now()).order_by("scheduled_at").values_list("id", flat=True)[:100]
    for invoice_id in ids:
        emit_invoice.delay(invoice_id)
    from django.conf import settings
    from pathlib import Path
    if settings.DRIVE_FOLDER_ID and Path(settings.DRIVE_CREDENTIALS_FILE).is_file():
        uploaded = InvoiceArchive.objects.filter(status="uploaded").values_list("invoice_id", flat=True)
        for invoice_id in Invoice.objects.filter(status="authorized").exclude(pk__in=uploaded).values_list("id", flat=True)[:100]:
            store_invoice.delay(invoice_id)
    if settings.EMAIL_ENABLED:
        from datetime import timedelta
        from django.db.models import Q
        InvoiceEmail.objects.filter(status="sending", updated_at__lt=timezone.now() - timedelta(minutes=15)).update(
            status="uncertain", last_error="Envío interrumpido sin confirmación. Revisar Enviados antes de reenviar.")
        excluded = InvoiceEmail.objects.filter(Q(status__in=["sent", "sending", "uncertain"])
            | Q(attempts__gte=settings.EMAIL_MAX_ATTEMPTS) | Q(next_attempt_at__gt=timezone.now())).values_list("invoice_id", flat=True)
        for invoice_id in Invoice.objects.filter(status="authorized").exclude(pk__in=excluded).values_list("id", flat=True)[:100]:
            send_invoice_email.delay(invoice_id)
