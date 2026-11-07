"""Independent SMTP delivery: never emits invoices or uploads to Drive."""
import smtplib
import ssl
from datetime import timedelta
from email.message import EmailMessage
from email.utils import format_datetime, make_msgid
from pathlib import Path

from django.conf import settings
from django.core.validators import validate_email
from django.db import transaction
from django.utils import timezone

from .documents import invoice_filename
from .models import Invoice, InvoiceEmail
from .pdf import amount, invoice_pdf
from .validation import missing_data
from .audit import notify, resolve_notice


class MailNotConfigured(Exception):
    pass


class MailNotSent(Exception):
    """No DATA was accepted; a bounded retry is safe."""


class MailUncertain(Exception):
    """The server might have accepted DATA. Do not automatically resend."""


def smtp_password():
    path = Path(settings.EMAIL_PASSWORD_FILE)
    if not settings.EMAIL_HOST_USER or not path.is_file():
        raise MailNotConfigured("Falta configuración SMTP o contraseña de aplicación. Ver docs/CORREO.md.")
    password = "".join(path.read_text(encoding="utf-8-sig").split())
    if not password:
        raise MailNotConfigured("El archivo de contraseña SMTP está vacío.")
    return password


class SmtpClient:
    def send(self, message):
        password = smtp_password()
        smtp = None
        try:
            try:
                smtp = smtplib.SMTP(settings.EMAIL_HOST, settings.EMAIL_PORT, timeout=settings.EMAIL_TIMEOUT)
                smtp.ehlo()
                smtp.starttls(context=ssl.create_default_context())
                smtp.ehlo()
                smtp.login(settings.EMAIL_HOST_USER, password)
            except Exception:
                raise MailNotSent("No se pudo conectar o autenticar con SMTP. Revisar configuración.") from None
            try:
                refused = smtp.send_message(message, from_addr=message["From"], to_addrs=[message["To"]])
            except (smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused, smtplib.SMTPDataError):
                raise MailNotSent("SMTP rechazó el mensaje o su destinatario.") from None
            except Exception:
                raise MailUncertain("Se perdió la confirmación SMTP. Revisar Enviados antes de reenviar.") from None
            if refused:
                raise MailNotSent("SMTP no aceptó al destinatario.")
        finally:
            # A failed QUIT must never turn an accepted message into a retry.
            if smtp:
                try:
                    smtp.quit()
                except Exception:
                    try:
                        smtp.close()
                    except Exception:
                        pass


def build_message(invoice, delivery):
    errors = missing_data(invoice.issuer_snapshot, invoice.customer_snapshot)
    if errors:
        raise MailNotConfigured("No se envía: " + " ".join(errors))
    validate_email(delivery.recipient)
    validate_email(delivery.sender)
    if settings.EMAIL_TEST_RECIPIENT and delivery.recipient != settings.EMAIL_TEST_RECIPIENT:
        raise MailNotConfigured("El destinatario no coincide con la casilla de pruebas configurada.")
    if not settings.EMAIL_TEST_RECIPIENT and not settings.EMAIL_CUSTOMER_DELIVERY_ENABLED:
        raise MailNotConfigured("El envío a clientes reales está deshabilitado.")
    filename = invoice_filename(invoice)
    letter = "A" if invoice.invoice_type == 1 else "B"
    identifier = f"{letter} {invoice.point_of_sale:05}-{invoice.number:08}"
    message = EmailMessage()
    message["From"], message["To"] = delivery.sender, delivery.recipient
    message["Message-ID"] = delivery.message_id
    message["Date"] = format_datetime(timezone.now())
    message["Subject"] = f"[PRUEBA - SIN VALIDEZ FISCAL] Kairos - Factura {identifier} - {invoice.period}"
    message.set_content(
        f"Hola {invoice.customer_snapshot['name']},\n\n"
        f"Adjuntamos la factura de prueba {identifier}, correspondiente al período {invoice.period}.\n"
        f"Importe total: ARS {amount(invoice.request_payload['ImpTotal'])}.\n\n"
        "Este comprobante fue emitido en HOMOLOGACIÓN y NO tiene validez fiscal.\n"
        "No corresponde realizar ningún pago por esta prueba.\n\nSaludos,\nKairos\n")
    message.add_attachment(invoice_pdf(invoice), maintype="application", subtype="pdf", filename=filename)
    return message


def deliver_invoice(invoice_id, client=None):
    if not settings.EMAIL_ENABLED:
        return
    invoice = Invoice.objects.get(pk=invoice_id)
    if invoice.status != "authorized":
        return
    recipient = settings.EMAIL_TEST_RECIPIENT or invoice.customer_snapshot.get("email", "")
    delivery, _ = InvoiceEmail.objects.get_or_create(invoice=invoice, defaults={
        "recipient": recipient, "sender": settings.DEFAULT_FROM_EMAIL,
        "message_id": make_msgid(domain="kairos.local")})
    # Commit sending state before talking to SMTP. Redelivery after a crash must
    # not send blindly; stale sending records are later marked uncertain by Beat.
    with transaction.atomic():
        delivery = InvoiceEmail.objects.select_for_update().get(pk=delivery.pk)
        if delivery.status in ("sent", "sending", "uncertain") or delivery.attempts >= settings.EMAIL_MAX_ATTEMPTS:
            return
        if delivery.next_attempt_at and delivery.next_attempt_at > timezone.now():
            return
        try:
            if client is None:
                smtp_password()  # Missing credentials must be detected before marking an SMTP attempt.
            message = build_message(invoice, delivery)
        except MailNotConfigured as error:
            delivery.status, delivery.last_error = "not_configured", str(error)[:250]
            delivery.save()
            notify(f"email:{invoice.pk}", f"Correo de factura {invoice.pk}: {delivery.last_error}")
            return
        except Exception:
            delivery.status, delivery.last_error = "error", "No se pudo preparar el PDF o el destinatario. Revisar los datos."
            delivery.attempts += 1
            delivery.next_attempt_at = timezone.now() + timedelta(minutes=2 ** delivery.attempts)
            delivery.save()
            return
        delivery.status, delivery.last_error = "sending", ""
        delivery.attempts += 1
        delivery.next_attempt_at = None
        delivery.save()
    with transaction.atomic():
        delivery = InvoiceEmail.objects.select_for_update().get(pk=delivery.pk)
        if delivery.status != "sending":
            return
        try:
            (client or SmtpClient()).send(message)
            delivery.status, delivery.last_error = "sent", ""
            delivery.sent_at = timezone.now()
            resolve_notice(f"email:{invoice.pk}")
        except MailNotSent as error:
            delivery.status, delivery.last_error = "error", str(error)[:250]
            delivery.next_attempt_at = timezone.now() + timedelta(minutes=2 ** delivery.attempts)
        except MailNotConfigured as error:
            delivery.status, delivery.last_error = "not_configured", str(error)[:250]
        except Exception:
            delivery.status = "uncertain"
            delivery.last_error = "Resultado SMTP incierto. Revisar Enviados; no se reintenta automáticamente."
        delivery.save()
        if delivery.status != "sent":
            notify(f"email:{invoice.pk}", f"Correo de factura {invoice.pk}: {delivery.last_error}")
