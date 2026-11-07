from unittest.mock import Mock, patch
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.utils import timezone
from .archiving import archive_invoice
from .models import Client, Invoice, InvoiceArchive


@override_settings(DRIVE_FOLDER_ID="test-folder")
class ArchiveTests(TestCase):
    def setUp(self):
        user = User.objects.create_user("archive-user")
        customer = Client.objects.create(name="Cliente de prueba", document_type=99, document_number="0", vat_condition=5,
                                         address="Domicilio de prueba", email="test@example.com")
        date = timezone.localdate()
        self.invoice = Invoice.objects.create(client=customer, customer_snapshot={"name": customer.name},
            issuer_snapshot={"cuit": "20123456786"}, concept="Servicio", period=date.strftime("%Y-%m"), invoice_type=6,
            point_of_sale=1, net_amount="100.00", issue_date=date, service_from=date, service_to=date, due_date=date,
            scheduled_at=timezone.now(), status="authorized", number=1, cae="12345678901234", created_by=user)
        self.client = Mock()
        self.client.reserve_file_id.return_value = "reserved-file"
        self.client.get_file.return_value = None
        self.remote = {"id": "reserved-file", "parents": ["test-folder"],
            "appProperties": {"kairos_archive_key": "20123456786:6:1:1"},
            "webViewLink": "https://drive.google.com/file/d/reserved-file/view"}
        self.client.upload_pdf.return_value = self.remote

    @patch("billing.archiving.invoice_pdf", return_value=b"%PDF test")
    def test_duplicate_task_only_uploads_one_file(self, render):
        archive_invoice(self.invoice.pk, self.client)
        archive_invoice(self.invoice.pk, self.client)
        self.client.upload_pdf.assert_called_once()
        self.client.reserve_file_id.assert_called_once()
        self.assertEqual(InvoiceArchive.objects.get(invoice=self.invoice).status, "uploaded")
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, "authorized")

    @patch("billing.archiving.invoice_pdf", return_value=b"%PDF test")
    def test_upload_timeout_reconciles_reserved_id_without_second_upload(self, render):
        self.client.upload_pdf.side_effect = TimeoutError()
        archive_invoice(self.invoice.pk, self.client)
        record = InvoiceArchive.objects.get(invoice=self.invoice)
        self.assertEqual(record.status, "error")
        self.assertEqual(record.drive_file_id, "reserved-file")
        self.client.get_file.return_value = self.remote
        archive_invoice(self.invoice.pk, self.client)
        record.refresh_from_db()
        self.assertEqual(record.status, "uploaded")
        self.client.reserve_file_id.assert_called_once()
        self.client.upload_pdf.assert_called_once()

    def test_wrong_folder_or_invoice_does_not_overwrite_existing_file(self):
        self.client.get_file.return_value = {**self.remote, "parents": ["another-folder"]}
        archive_invoice(self.invoice.pk, self.client)
        self.assertEqual(InvoiceArchive.objects.get(invoice=self.invoice).status, "error")
        self.client.upload_pdf.assert_not_called()

    @override_settings(DRIVE_CREDENTIALS_FILE="/missing/drive-oauth.json")
    def test_missing_drive_credentials_does_not_change_fiscal_status(self):
        with patch("billing.arca.ArcaClient.from_environment") as arca:
            archive_invoice(self.invoice.pk)
            arca.assert_not_called()
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, "authorized")
        self.assertEqual(InvoiceArchive.objects.get(invoice=self.invoice).status, "not_configured")

    def test_pending_invoice_is_never_archived(self):
        self.invoice.status = "pending"
        self.invoice.save()
        archive_invoice(self.invoice.pk, self.client)
        self.assertFalse(InvoiceArchive.objects.exists())
        self.client.reserve_file_id.assert_not_called()
