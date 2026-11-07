"""Persist number + request BEFORE sending; reconcile uncertain results, never blindly resend."""
from django.db import transaction
from django.utils import timezone
from .arca import ArcaClient, Rejected
from .domain import build_detail, matches_authorized
from .models import FiscalSequence, Invoice
from .validation import missing_data
from .audit import record, notify, resolve_notice


def detail_for(invoice, number):
    data = {field: getattr(invoice, field) for field in ["net_amount", "vat_treatment", "invoice_type", "customer_snapshot"]}
    for field in ["issue_date", "service_from", "service_to", "due_date"]:
        data[field] = getattr(invoice, field).isoformat()
    return build_detail(data, number)


def process_invoice(invoice_id, client=None):
    invoice = Invoice.objects.get(pk=invoice_id)
    if invoice.status in ("authorized", "rejected", "blocked", "cancelled") or invoice.scheduled_at > timezone.now():
        return
    errors = missing_data(invoice.issuer_snapshot, invoice.customer_snapshot)
    if invoice.number is None and invoice.issue_date != timezone.localdate():
        errors.append("La fecha de ejecución venció: revisar y reprogramar.")
    if errors:
        Invoice.objects.filter(pk=invoice_id).exclude(status__in=["authorized", "cancelled"]).update(status="blocked", last_error=" ".join(errors)[:250])
        notify(f"invoice:{invoice_id}", f"Factura {invoice_id}: " + " ".join(errors))
        return
    sequence, _ = FiscalSequence.objects.get_or_create(point_of_sale=invoice.point_of_sale, invoice_type=invoice.invoice_type)
    try:
        client = client or ArcaClient.from_environment()
    except Exception:
        Invoice.objects.filter(pk=invoice_id).exclude(status="authorized").update(
            last_error="Autenticación no disponible. Ver configuración y docs/HOMOLOGACION.md.")
        notify(f"invoice:{invoice_id}", f"Factura {invoice_id}: autenticación ARCA no disponible.")
        return

    # Phase 1 commits the reserved fiscal number. A crash after this commit is recoverable.
    with transaction.atomic():
        FiscalSequence.objects.select_for_update().get(pk=sequence.pk)
        invoice = Invoice.objects.select_for_update().get(pk=invoice_id)
        if invoice.status in ("authorized", "rejected", "blocked", "cancelled"):
            return
        unresolved = Invoice.objects.filter(point_of_sale=invoice.point_of_sale, invoice_type=invoice.invoice_type,
            number__isnull=False).exclude(pk=invoice.pk).exclude(status__in=["authorized", "cancelled"])
        if unresolved.exists():
            invoice.last_error = "Serie detenida: resolver un comprobante anterior reservado."
            invoice.save(update_fields=["last_error"])
            return
        if invoice.number is None:
            try:
                invoice.number = client.last_number(invoice.point_of_sale, invoice.invoice_type) + 1
                invoice.request_payload = detail_for(invoice, invoice.number)
            except Exception:
                invoice.last_error = "No se pudo preparar la emisión; revisar conexión y datos."
                invoice.save(update_fields=["last_error"])
                notify(f"invoice:{invoice_id}", f"Factura {invoice_id}: {invoice.last_error}")
                return
        invoice.status = "processing"
        invoice.save()

    # Phase 2 holds the series lock throughout reconciliation/authorization.
    with transaction.atomic():
        FiscalSequence.objects.select_for_update().get(pk=sequence.pk)
        invoice = Invoice.objects.select_for_update().get(pk=invoice_id)
        if invoice.status in ("authorized", "rejected", "blocked", "cancelled"):
            return
        invoice.attempts += 1
        try:
            remote = client.consult(invoice.point_of_sale, invoice.invoice_type, invoice.number)
            if remote:
                if not matches_authorized(invoice.request_payload, remote):
                    invoice.status = "blocked"
                    invoice.last_error = "Número ocupado o datos diferentes; requiere revisión administrativa."
                    invoice.save()
                    notify(f"invoice:{invoice_id}", f"Factura {invoice_id}: {invoice.last_error}")
                    return
                result = {"CAE": remote["CodAutorizacion"], "CAEFchVto": remote["FchVto"],
                          "Observaciones": remote.get("Observaciones") or {}}
            else:
                result = client.authorize(invoice.point_of_sale, invoice.invoice_type, invoice.request_payload)
            invoice.status = "authorized"
            invoice.cae = result["CAE"]
            invoice.cae_expiry = result["CAEFchVto"]
            invoice.observations = result.get("Observaciones") or {}
            invoice.last_error = ""
            resolve_notice(f"invoice:{invoice.pk}")
            record(None, "invoice.authorized", invoice, {"number": invoice.number, "cae": invoice.cae})
        except Rejected as error:
            invoice.status, invoice.last_error = "rejected", str(error)[:250]
        except Exception:
            invoice.status = "uncertain"
            invoice.last_error = "Resultado incierto. La próxima ejecución consultará ARCA antes de emitir."
        invoice.save()
        if invoice.status != "authorized":
            notify(f"invoice:{invoice.pk}", f"Factura {invoice.pk}: {invoice.last_error}")
