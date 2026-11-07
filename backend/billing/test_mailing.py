import io
import smtplib
from datetime import timedelta
from unittest.mock import Mock, patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.utils import timezone
from pypdf import PdfReader
from rest_framework.test import APIClient

from .mailing import MailNotSent, MailUncertain, SmtpClient, deliver_invoice
from .models import Client, Invoice, InvoiceEmail
from .services import detail_for


@override_settings(EMAIL_ENABLED=True, DEFAULT_FROM_EMAIL="sender@example.com", EMAIL_TEST_RECIPIENT="test@example.com")
class MailingTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser("mail-user", "test@example.com", password="test-only")
        self.customer = Client.objects.create(name="Cliente", document_type=99, document_number="0", vat_condition=5,
                                             address="Prueba", email="original@example.com")
        date = timezone.localdate()
        self.invoice = Invoice.objects.create(client=self.customer, customer_snapshot={
            "name": "Cliente", "document_type": 99, "document_number": "0", "vat_condition": 5,
            "address": "Prueba", "email": "original@example.com"}, issuer_snapshot={
            "name": "Kairos", "cuit": "20123456786", "address": "Prueba", "vat": "Responsable inscripto",
            "iibb": "Prueba", "start_date": "2020-01-01"},
            concept="Servicio", period=date.strftime("%Y-%m"), invoice_type=6, point_of_sale=1,
            net_amount="100.00", issue_date=date, service_from=date, service_to=date, due_date=date,
            scheduled_at=timezone.now(), status="authorized", number=1, cae="12345678901234", cae_expiry="20261117", created_by=self.user)
        self.invoice.request_payload = detail_for(self.invoice, 1)
        self.invoice.save()
        self.smtp = Mock()

    def test_pdf_is_attached_and_test_recipient_overrides_customer_email(self):
        deliver_invoice(self.invoice.pk, self.smtp)
        message = self.smtp.send.call_args.args[0]
        self.assertEqual(message["To"], "test@example.com")
        self.assertEqual(message["From"], "sender@example.com")
        self.assertIn("PRUEBA", message["Subject"])
        self.assertIn("NO tiene validez fiscal", message.get_body().get_content())
        attachments = list(message.iter_attachments())
        self.assertEqual(len(attachments), 1)
        self.assertEqual(attachments[0].get_content_type(), "application/pdf")
        self.assertTrue(attachments[0].get_filename().endswith("B-00001-00000001.pdf"))
        document = PdfReader(io.BytesIO(attachments[0].get_payload(decode=True)))
        self.assertEqual(len(document.pages), 3)
        self.assertIn(self.invoice.cae, document.pages[0].extract_text())
        delivery = InvoiceEmail.objects.get(invoice=self.invoice)
        self.assertEqual(delivery.status, "sent")
        self.assertIsNotNone(delivery.sent_at)

    def test_duplicate_task_never_sends_again(self):
        deliver_invoice(self.invoice.pk, self.smtp)
        deliver_invoice(self.invoice.pk, self.smtp)
        self.smtp.send.assert_called_once()
        self.assertEqual(InvoiceEmail.objects.count(), 1)

    def test_custom_message_is_used_without_removing_test_footer(self):
        self.invoice.email_subject = "Tu factura de {{periodo}}"
        self.invoice.email_body = "Hola {{cliente}}, gracias por confiar en Kairos. Total: {{total}}"
        self.invoice.save()
        deliver_invoice(self.invoice.pk, self.smtp)
        message = self.smtp.send.call_args.args[0]
        self.assertIn(self.invoice.period, message["Subject"])
        self.assertIn("PRUEBA", message["Subject"])
        self.assertIn("gracias por confiar", message.get_body().get_content())
        self.assertIn("NO tiene validez fiscal", message.get_body().get_content())

    def test_uncertain_result_does_not_retry_or_reemit(self):
        self.smtp.send.side_effect = MailUncertain()
        with patch("billing.arca.ArcaClient.from_environment") as arca:
            deliver_invoice(self.invoice.pk, self.smtp)
            deliver_invoice(self.invoice.pk, self.smtp)
            arca.assert_not_called()
        self.smtp.send.assert_called_once()
        self.assertEqual(InvoiceEmail.objects.get(invoice=self.invoice).status, "uncertain")
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, "authorized")

    def test_known_failure_has_backoff_then_can_retry(self):
        self.smtp.send.side_effect = MailNotSent("No fue aceptado")
        deliver_invoice(self.invoice.pk, self.smtp)
        delivery = InvoiceEmail.objects.get(invoice=self.invoice)
        self.assertEqual(delivery.status, "error")
        self.assertGreater(delivery.next_attempt_at, timezone.now())
        deliver_invoice(self.invoice.pk, self.smtp)
        self.smtp.send.assert_called_once()
        InvoiceEmail.objects.filter(pk=delivery.pk).update(next_attempt_at=timezone.now()-timedelta(seconds=1))
        self.smtp.send.side_effect = None
        deliver_invoice(self.invoice.pk, self.smtp)
        delivery.refresh_from_db()
        self.assertEqual(delivery.status, "sent")
        self.assertEqual(delivery.attempts, 2)

    def test_crash_after_sending_state_does_not_resend_on_redelivery(self):
        InvoiceEmail.objects.create(invoice=self.invoice, recipient="test@example.com", sender="sender@example.com",
                                    message_id="<test@example.com>", status="sending", attempts=1)
        deliver_invoice(self.invoice.pk, self.smtp)
        self.smtp.send.assert_not_called()

    def test_retry_limit_stops_sending(self):
        InvoiceEmail.objects.create(invoice=self.invoice, recipient="test@example.com", sender="sender@example.com",
                                    message_id="<test@example.com>", status="error", attempts=3)
        deliver_invoice(self.invoice.pk, self.smtp)
        self.smtp.send.assert_not_called()

    def test_sent_endpoint_does_not_queue_a_second_delivery(self):
        deliver_invoice(self.invoice.pk, self.smtp)
        client = APIClient()
        client.force_authenticate(self.user)
        with patch("billing.views.send_invoice_email.delay") as queue:
            response = client.post(f"/api/invoices/{self.invoice.pk}/email/")
            self.assertEqual(response.status_code, 200)
            queue.assert_not_called()

    @override_settings(EMAIL_PASSWORD_FILE="/missing/smtp-password.txt", EMAIL_HOST_USER="sender@example.com")
    def test_missing_password_is_reported_without_attempting_smtp(self):
        with patch("billing.mailing.smtplib.SMTP") as smtp:
            deliver_invoice(self.invoice.pk)
            smtp.assert_not_called()
        self.assertEqual(InvoiceEmail.objects.get(invoice=self.invoice).status, "not_configured")

    @override_settings(EMAIL_ENABLED=False)
    def test_disabled_email_does_not_create_work(self):
        deliver_invoice(self.invoice.pk, self.smtp)
        self.assertFalse(InvoiceEmail.objects.exists())
        self.smtp.send.assert_not_called()

    def test_unauthorized_invoice_is_not_sent(self):
        self.invoice.status = "pending"
        self.invoice.save()
        deliver_invoice(self.invoice.pk, self.smtp)
        self.assertFalse(InvoiceEmail.objects.exists())


@override_settings(EMAIL_HOST="smtp.gmail.com", EMAIL_PORT=587, EMAIL_HOST_USER="sender@example.com", EMAIL_TIMEOUT=30)
class SmtpTransportTests(TestCase):
    def message(self):
        from email.message import EmailMessage
        message = EmailMessage()
        message["From"], message["To"] = "sender@example.com", "test@example.com"
        message.set_content("Prueba")
        return message

    @patch("billing.mailing.smtp_password", return_value="fake-app-password")
    @patch("billing.mailing.smtplib.SMTP")
    def test_failed_quit_does_not_turn_accepted_mail_into_a_retry(self, smtp_class, password):
        smtp = smtp_class.return_value
        smtp.send_message.return_value = {}
        smtp.quit.side_effect = OSError()
        SmtpClient().send(self.message())
        smtp.starttls.assert_called_once()
        smtp.login.assert_called_once_with("sender@example.com", "fake-app-password")
        smtp.send_message.assert_called_once()
        smtp.set_debuglevel.assert_not_called()

    @patch("billing.mailing.smtp_password", return_value="fake-app-password")
    @patch("billing.mailing.smtplib.SMTP")
    def test_authentication_failure_is_known_not_sent(self, smtp_class, password):
        smtp_class.return_value.login.side_effect = smtplib.SMTPAuthenticationError(535, b"rejected")
        with self.assertRaises(MailNotSent):
            SmtpClient().send(self.message())
        smtp_class.return_value.send_message.assert_not_called()

    @patch("billing.mailing.smtp_password", return_value="fake-app-password")
    @patch("billing.mailing.smtplib.SMTP")
    def test_send_timeout_is_uncertain(self, smtp_class, password):
        smtp_class.return_value.send_message.side_effect = TimeoutError()
        with self.assertRaises(MailUncertain):
            SmtpClient().send(self.message())

    @patch("billing.mailing.smtp_password", return_value="fake-app-password")
    @patch("billing.mailing.smtplib.SMTP")
    def test_explicit_data_rejection_is_known_not_sent(self, smtp_class, password):
        smtp_class.return_value.send_message.side_effect = smtplib.SMTPDataError(550, b"rejected")
        with self.assertRaises(MailNotSent):
            SmtpClient().send(self.message())
