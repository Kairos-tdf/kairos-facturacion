"""Operator decisions keep history and consult ARCA before altering a reserved request."""
from email.utils import make_msgid
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from .arca import ArcaClient
from .audit import record, notify, resolve_notice
from .domain import matches_authorized
from .models import Invoice, FiscalSequence, InvoiceEmail
from .serializers import InvoiceSerializer, ClientSerializer
from .services import detail_for


def reason(data):
    text = str(data.get("reason", "")).strip()
    if len(text) < 5:
        raise ValidationError("Indicar un motivo de al menos 5 caracteres.")
    return text[:500]


def invoice_input(invoice):
    fields = ("concept", "period", "invoice_type", "net_amount", "vat_treatment", "hours", "hourly_rate",
              "issue_date", "service_from", "service_to", "due_date", "scheduled_at", "source", "external_id", "email_subject", "email_body", "service_location", "contract_reference", "payment_terms")
    return {**{field: getattr(invoice, field) for field in fields}, "client": invoice.client_id}


def reserve_lock(invoice):
    sequence, _ = FiscalSequence.objects.get_or_create(point_of_sale=invoice.point_of_sale, invoice_type=invoice.invoice_type)
    FiscalSequence.objects.select_for_update().get(pk=sequence.pk)


def reconcile(invoice_id, actor, data, client=None):
    note = reason(data)
    reference = Invoice.objects.get(pk=invoice_id)
    if reference.number is None:
        raise ValidationError("No hay un número reservado para consultar.")
    client = client or ArcaClient.from_environment()
    with transaction.atomic():
        reserve_lock(reference)
        invoice = Invoice.objects.select_for_update().get(pk=invoice_id)
        if invoice.status in ("authorized", "cancelled"):
            return invoice
        remote = client.consult(invoice.point_of_sale, invoice.invoice_type, invoice.number)
        if remote and matches_authorized(invoice.request_payload, remote):
            invoice.status, invoice.cae, invoice.cae_expiry = "authorized", remote["CodAutorizacion"], remote["FchVto"]
            invoice.observations, invoice.last_error = remote.get("Observaciones") or {}, ""
            resolve_notice(f"invoice:{invoice.pk}")
        else:
            invoice.status = "blocked"
            invoice.last_error = "El número está ocupado por datos distintos." if remote else "ARCA no registra el comprobante: revisar datos y fecha antes de reintentar."
            notify(f"invoice:{invoice.pk}", f"Factura {invoice.pk}: {invoice.last_error}")
        invoice.save()
        record(actor, "invoice.reconciled", invoice, {"reason": note, "found": bool(remote), "status": invoice.status})
        return invoice


def correct(invoice_id, actor, data, client=None):
    note = reason(data)
    reference = Invoice.objects.get(pk=invoice_id)
    if reference.number is not None:
        client = client or ArcaClient.from_environment()
    with transaction.atomic():
        reserve_lock(reference)
        invoice = Invoice.objects.select_for_update().get(pk=invoice_id)
        if invoice.status not in ("pending", "rejected", "blocked") or invoice.cae:
            raise ValidationError("Consultar primero los casos inciertos. No se modifica un comprobante autorizado o en proceso.")
        if invoice.number is not None and client.consult(invoice.point_of_sale, invoice.invoice_type, invoice.number) is not None:
            raise ValidationError("El número existe en ARCA; consultar/reconciliar, no corregir su contenido.")
        allowed = {"client", "concept", "period", "net_amount", "vat_treatment", "hours", "hourly_rate",
                   "issue_date", "service_from", "service_to", "due_date", "scheduled_at", "email_subject", "email_body", "service_location", "contract_reference", "payment_terms"}
        before = {"input": invoice_input(invoice), "request": invoice.request_payload, "status": invoice.status}
        payload = {**invoice_input(invoice), **{k: v for k, v in data.items() if k in allowed}}
        serializer = InvoiceSerializer(invoice, data=payload)
        serializer.is_valid(raise_exception=True)
        if timezone.localtime(serializer.validated_data["scheduled_at"]).date() < timezone.localdate():
            raise ValidationError("Reprogramar para hoy o una fecha futura.")
        invoice = serializer.save()
        invoice.customer_snapshot = dict(ClientSerializer(invoice.client).data)
        from .validation import issuer_data
        invoice.issuer_snapshot = issuer_data()
        invoice.status, invoice.last_error = "pending", ""
        invoice.request_payload = detail_for(invoice, invoice.number) if invoice.number is not None else {}
        invoice.save()
        record(actor, "invoice.corrected", invoice, {"reason": note, "before": before, "after": invoice_input(invoice)})
        resolve_notice(f"invoice:{invoice.pk}")
        return invoice


def cancel(invoice_id, actor, data, client=None):
    note = reason(data)
    reference = Invoice.objects.get(pk=invoice_id)
    if reference.number is not None:
        client = client or ArcaClient.from_environment()
    with transaction.atomic():
        reserve_lock(reference)
        invoice = Invoice.objects.select_for_update().get(pk=invoice_id)
        if invoice.status == "cancelled":
            return invoice
        if invoice.cae or invoice.status in ("authorized", "processing"):
            raise ValidationError("No se cancela una factura autorizada o en proceso.")
        if invoice.number is not None:
            remote = client.consult(invoice.point_of_sale, invoice.invoice_type, invoice.number)
            if remote and matches_authorized(invoice.request_payload, remote):
                raise ValidationError("El comprobante está autorizado en ARCA: reconciliar; no cancelar.")
        invoice.status, invoice.last_error = "cancelled", "Cancelada por Administración."
        invoice.save()
        record(actor, "invoice.cancelled", invoice, {"reason": note, "reserved_number": invoice.number})
        resolve_notice(f"invoice:{invoice.pk}")
        return invoice


def resolve_email(invoice_id, actor, data):
    note = reason(data)
    if data.get("confirm") is not True:
        raise ValidationError("Se requiere confirmación explícita para resolver o reenviar.")
    decision = data.get("decision")
    if decision not in ("confirmed_sent", "confirmed_not_sent", "resend"):
        raise ValidationError("Decisión inválida.")
    with transaction.atomic():
        delivery = InvoiceEmail.objects.select_for_update().get(invoice_id=invoice_id)
        if delivery.status == "sending" and delivery.updated_at > timezone.now()-timedelta(minutes=15):
            raise ValidationError("El envío puede seguir activo. Esperar antes de resolverlo.")
        if decision == "resend" and delivery.status != "sent":
            raise ValidationError("Para un caso incierto primero confirmar si fue enviado.")
        before = {"status": delivery.status, "recipient": delivery.recipient, "message_id": delivery.message_id,
                  "attempts": delivery.attempts, "sent_at": delivery.sent_at}
        if decision == "confirmed_sent":
            delivery.status, delivery.sent_at = "sent", delivery.sent_at or timezone.now()
        else:
            delivery.status, delivery.sent_at = "pending", None
            delivery.message_id, delivery.attempts, delivery.next_attempt_at = make_msgid(domain="kairos.local"), 0, None
        delivery.last_error = ""
        delivery.save()
        record(actor, "email."+decision, delivery.invoice, {"reason": note, "before": before, "new_message_id": delivery.message_id})
        resolve_notice(f"email:{invoice_id}")
        return delivery
