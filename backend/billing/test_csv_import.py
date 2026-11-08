import csv
import io
from datetime import timedelta
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from .csv_import import CLIENT_COLUMNS, INVOICE_COLUMNS, INVOICE_OPTIONAL_COLUMNS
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

    def extended(self, extra, amount="100.00"):
        return self.api.post("/api/batches/import-csv/", {"name": "Limpieza", "scheduled_at": self.schedule.isoformat(), "file": self.upload(INVOICE_COLUMNS + INVOICE_OPTIONAL_COLUMNS, [self.invoice_row(amount=amount) + extra])}, format="multipart")

    def test_cleaning_hours_and_service_details_survive_approval_and_pdf(self):
        response = self.extended(["2.00", "50.00", "Sede Centro", "LIM-001", "Cuenta corriente"])
        self.assertEqual(response.status_code, 201, response.data)
        response = self.api.post(f"/api/batches/{response.data['id']}/approve/", {})
        self.assertEqual(response.status_code, 200, response.data)
        invoice = Invoice.objects.get()
        self.assertEqual(str(invoice.hours), "2.00")
        self.assertEqual(invoice.service_location, "Sede Centro")
        self.assertEqual(invoice.contract_reference, "LIM-001")
        from .services import detail_for
        from .pdf import invoice_pdf
        from pypdf import PdfReader
        invoice.number, invoice.cae, invoice.cae_expiry = 1, "12345678901234", "20261231"
        invoice.request_payload = detail_for(invoice, 1)
        text = PdfReader(io.BytesIO(invoice_pdf(invoice))).pages[0].extract_text()
        for fragment in ["Sede Centro", "LIM-001", "Cuenta corriente", "horas"]:
            self.assertIn(fragment, text)

    def test_hours_need_positive_pair_and_matching_net(self):
        for extra in [["2.00", "", "", "", ""], ["0", "50", "", "", ""], ["2", "60", "", "", ""]]:
            response = self.extended(extra)
            self.assertEqual(response.status_code, 400, response.data)
        self.assertFalse(InvoiceBatch.objects.exists())

    def test_closed_service_accepts_empty_optional_hours(self):
        response = self.extended(["", "", "Sede", "", "Contado"])
        self.assertEqual(response.status_code, 201, response.data)
        item = InvoiceBatch.objects.get().items[0]
        self.assertIsNone(item["hours"])
        self.assertIsNone(item["hourly_rate"])

    def test_downloadable_examples_match_documented_columns_and_can_be_imported(self):
        Client.objects.create(name="Consumidor de prueba", document_type=99, document_number="0", vat_condition=5, address="Prueba", email="test@example.com")
        guide = self.api.get("/api/batches/csv-format/").data
        download = self.api.get("/api/batches/csv-template/")
        reader = csv.DictReader(io.StringIO(download.content.decode("utf-8-sig")))
        rows = list(reader)
        self.assertEqual(reader.fieldnames, [column["key"] for column in guide["columns"]])
        self.assertEqual(len(rows), 2)
        response = self.api.post("/api/batches/import-csv/", {"name": "Desde ejemplo", "scheduled_at": self.schedule.isoformat(), "file": SimpleUploadedFile("ejemplo.csv", download.content)}, format="multipart")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertFalse(Invoice.objects.exists())

    def test_invoice_export_respects_filters_and_includes_service_fields(self):
        created = self.extended(["2", "50", "Sede Centro", "LIM-001", "Contado"])
        self.api.post(f"/api/batches/{created.data['id']}/approve/", {})
        invoice = Invoice.objects.get()
        response = self.api.get(f"/api/invoices/export-csv/?client={self.customer.pk}&status=pending&search=Servicio&month={self.day[:7]}")
        self.assertEqual(response.status_code, 200)
        rows = list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["service_location"], invoice.service_location)
        self.assertEqual(rows[0]["hours"], "2.00")
        response = self.api.get("/api/invoices/export-csv/?status=authorized")
        self.assertEqual(list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig")))), [])

    def test_client_export_filters_and_escapes_spreadsheet_formulas(self):
        self.customer.name = "=1+1"
        self.customer.save()
        response = self.api.get("/api/clients/export-csv/?search=1%2B1&active=true")
        rows = list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["name"], "'=1+1")
        self.assertEqual(rows[0]["active"], "true")

    def test_csv_guides_and_exports_require_authentication(self):
        self.api.force_authenticate(user=None)
        for path in ["clients/csv-format", "batches/csv-template", "clients/export-csv", "invoices/export-csv"]:
            self.assertEqual(self.api.get(f"/api/{path}/").status_code, 403)
