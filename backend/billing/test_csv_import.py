import csv
import io
from datetime import timedelta
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from .csv_import import CLIENT_COLUMNS, INVOICE_COLUMNS
from .models import Client, Invoice, InvoiceBatch


@override_settings(ARCA_CUIT="20123456786", ISSUER_NAME="Kairos", ISSUER_ADDRESS="Prueba", ISSUER_IVA="Responsable inscripto", ISSUER_IIBB="Test", ISSUER_START_DATE="2020-01-01")
class CsvImportTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser("csv-reviewer", "test@example.com", "test")
        self.api = APIClient()
        self.api.force_authenticate(self.user)
        self.customer = Client.objects.create(name="Cliente", document_type=80, document_number="20987654321", vat_condition=1, address="Prueba", email="test@example.com")
        self.schedule = timezone.now() + timedelta(days=1)
        self.day = timezone.localtime(self.schedule).date().isoformat()

    def upload(self, columns, rows, delimiter=","):
        stream = io.StringIO()
        writer = csv.writer(stream, delimiter=delimiter)
        writer.writerow(columns)
        writer.writerows(rows)
        return SimpleUploadedFile("importacion.csv", stream.getvalue().encode("utf-8-sig"), content_type="text/csv")

    def invoice_row(self, concept="Servicio", document="20987654321", amount="100.00"):
        return [80, document, concept, self.day[:7], 1, amount, "vat_21", self.day, self.day, self.day]

    def invoices(self, rows, preview=False):
        return self.api.post("/api/batches/import-csv/" + ("?preview=true" if preview else ""), {
            "name": "CSV de prueba", "scheduled_at": self.schedule.isoformat(), "file": self.upload(INVOICE_COLUMNS, rows),
        }, format="multipart")

    def test_invoice_preview_never_creates_invoices_or_batch(self):
        response = self.invoices([self.invoice_row()], preview=True)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["total"], "121.00")
        self.assertFalse(Invoice.objects.exists())
        self.assertFalse(InvoiceBatch.objects.exists())

    def test_csv_custom_message_is_copied_into_draft(self):
        response = self.api.post("/api/batches/import-csv/", {"name": "Con mensaje", "scheduled_at": self.schedule.isoformat(), "file": self.upload(INVOICE_COLUMNS, [self.invoice_row()]), "email_subject": "Hola {{cliente}}", "email_body": "Gracias por elegir Kairos"}, format="multipart")
        self.assertEqual(response.status_code, 201, response.data)
        batch = InvoiceBatch.objects.get(pk=response.data["id"])
        self.assertEqual(batch.items[0]["email_body"], "Gracias por elegir Kairos")
        self.assertFalse(Invoice.objects.exists())

    def test_import_only_creates_draft_then_explicit_approval_creates_invoices(self):
        response = self.invoices([self.invoice_row()])
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["status"], "draft")
        self.assertFalse(Invoice.objects.exists())
        approved = self.api.post(f"/api/batches/{response.data['id']}/approve/", {})
        self.assertEqual(approved.status_code, 200, approved.data)
        invoice = Invoice.objects.get()
        self.assertEqual(invoice.status, "pending")
        self.assertIsNone(invoice.number)
        self.assertEqual(invoice.issue_date.isoformat(), self.day)

    def test_unknown_customer_and_invalid_second_row_leave_nothing(self):
        for row in [self.invoice_row("Otro", document="20123456786"), self.invoice_row("Otro", amount="")]:
            response = self.invoices([self.invoice_row(), row])
            self.assertEqual(response.status_code, 400, response.data)
            self.assertFalse(InvoiceBatch.objects.exists())
            self.assertFalse(Invoice.objects.exists())

    def test_duplicate_business_period_inside_csv_rejected(self):
        response = self.invoices([self.invoice_row(), self.invoice_row()])
        self.assertEqual(response.status_code, 400)
        self.assertFalse(InvoiceBatch.objects.exists())

    def test_client_preview_and_semicolon_import(self):
        row = ["Cliente CSV", 99, 0, 5, "Prueba", "csv@example.com", "true"]
        response = self.api.post("/api/clients/import-csv/?preview=true", {"file": self.upload(CLIENT_COLUMNS, [row], ";")}, format="multipart")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(Client.objects.count(), 1)
        response = self.api.post("/api/clients/import-csv/", {"file": self.upload(CLIENT_COLUMNS, [row], ";")}, format="multipart")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(Client.objects.count(), 2)

    def test_client_import_rolls_back_previous_rows_on_error(self):
        rows = [["Nuevo", 99, 0, 5, "Prueba", "csv@example.com", "true"], ["Inválido", 96, "12345678", 5, "Prueba", "no-es-correo", "true"]]
        response = self.api.post("/api/clients/import-csv/", {"file": self.upload(CLIENT_COLUMNS, rows)}, format="multipart")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Client.objects.count(), 1)

    def test_duplicate_client_in_preview_rejected_without_writes(self):
        row = ["Nuevo", 99, 0, 5, "Prueba", "csv@example.com", "true"]
        response = self.api.post("/api/clients/import-csv/?preview=true", {"file": self.upload(CLIENT_COLUMNS, [row, row])}, format="multipart")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Client.objects.count(), 1)

    def test_editing_client_does_not_rewrite_authorized_snapshot(self):
        response = self.invoices([self.invoice_row()])
        self.api.post(f"/api/batches/{response.data['id']}/approve/", {})
        invoice = Invoice.objects.get()
        invoice.status, invoice.cae = "authorized", "12345678901234"
        invoice.save()
        response = self.api.put(f"/api/clients/{self.customer.pk}/", {"name": "Nuevo nombre", "document_type": 80, "document_number": self.customer.document_number, "vat_condition": 1, "address": "Otro domicilio", "email": "otro@example.com", "active": True})
        self.assertEqual(response.status_code, 200, response.data)
        invoice.refresh_from_db()
        self.assertEqual(invoice.customer_snapshot["name"], "Cliente")
