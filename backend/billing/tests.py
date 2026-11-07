from datetime import timedelta
from unittest.mock import Mock, patch
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from .domain import build_detail
from .models import Client, Invoice
from .services import process_invoice


@override_settings(ISSUER_NAME="Kairos", ISSUER_ADDRESS="Prueba 123", ISSUER_IVA="Responsable inscripto", ISSUER_IIBB="Test", ISSUER_START_DATE="2020-01-01")
class BillingTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser("admin", "test@example.com", password="test-only")
        self.customer = Client.objects.create(name="Test", document_type=80, document_number="20123456786",
            vat_condition=1, address="Test 123", email="test@example.com")
        date = timezone.localdate()
        self.invoice = Invoice.objects.create(client=self.customer, customer_snapshot={
            "document_type":80, "document_number":"20123456786", "vat_condition":1,
            "name":"Test", "address":"Prueba", "email":"test@example.com"},
            issuer_snapshot={"cuit":"20123456786", "name":"Kairos", "address":"Prueba", "vat":"Responsable inscripto", "iibb":"Test", "start_date":"2020-01-01"},
            concept="Servicio", period=date.strftime("%Y-%m"), invoice_type=6, point_of_sale=1, net_amount="100.00",
            issue_date=date, service_from=date, service_to=date, due_date=date,
            scheduled_at=timezone.now()-timedelta(minutes=1), created_by=self.user)
        self.arca = Mock()
        self.arca.last_number.return_value = 0
        self.arca.consult.return_value = None
        self.arca.authorize.return_value = {"CAE":"12345678901234", "CAEFchVto":"20261113"}

    def test_duplicate_delivery_does_not_emit_twice(self):
        process_invoice(self.invoice.pk, self.arca)
        process_invoice(self.invoice.pk, self.arca)
        self.arca.authorize.assert_called_once()
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, "authorized")

    def test_timeout_then_reconciliation_never_resends(self):
        self.arca.authorize.side_effect = TimeoutError()
        process_invoice(self.invoice.pk, self.arca)
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, "uncertain")
        self.arca.consult.return_value = {**self.invoice.request_payload, "Resultado":"A",
            "CodAutorizacion":"12345678901234", "FchVto":"20261113"}
        process_invoice(self.invoice.pk, self.arca)
        self.arca.authorize.assert_called_once()
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, "authorized")

    def test_conflicting_remote_invoice_blocks_series(self):
        self.arca.consult.return_value = {"Resultado":"A", "CodAutorizacion":"999"}
        process_invoice(self.invoice.pk, self.arca)
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, "blocked")
        self.arca.authorize.assert_not_called()

    def test_uncertain_number_prevents_later_invoice_in_same_series(self):
        self.arca.authorize.side_effect = TimeoutError()
        process_invoice(self.invoice.pk, self.arca)
        later = Invoice.objects.get(pk=self.invoice.pk)
        later.pk, later.number = None, None
        later.concept, later.status, later.request_payload = "Otro servicio", "pending", {}
        later.save()
        process_invoice(later.pk, self.arca)
        self.arca.authorize.assert_called_once()
        self.arca.last_number.assert_called_once()
        later.refresh_from_db()
        self.assertEqual(later.status, "pending")
        self.assertIsNone(later.number)

    def test_same_business_period_rejected_by_database(self):
        self.invoice.pk = None
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.invoice.save()

    def test_unauthenticated_api_is_denied(self):
        self.assertEqual(APIClient().get("/api/invoices/").status_code, 403)

    def test_consumer_final_requires_zero_document_and_consistent_vat_condition(self):
        from .serializers import ClientSerializer
        data = {"name": "Prueba", "document_type": 99, "document_number": "0", "vat_condition": 5,
                "address": "Prueba", "email": "test@example.com", "active": True}
        self.assertTrue(ClientSerializer(data=data).is_valid())
        self.assertFalse(ClientSerializer(data={**data, "document_number": "123"}).is_valid())
        self.assertFalse(ClientSerializer(data={**data, "vat_condition": 1}).is_valid())

    def test_emission_demo_requires_explicit_flag_and_sandbox_endpoints(self):
        from django.core.management import call_command
        from django.core.management.base import CommandError
        path = "billing.management.commands.test_arca_emission"
        with patch(path + ".ArcaClient.from_environment") as client:
            with self.assertRaises(CommandError):
                call_command("test_arca_emission", email="test@example.com")
            with patch(path + ".WSFE", "https://servicios1.afip.gov.ar/wsfev1/service.asmx?WSDL"):
                with self.assertRaises(CommandError):
                    call_command("test_arca_emission", email="test@example.com", emit=True)
            client.assert_not_called()

    def test_csv_is_atomic(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        client = APIClient()
        client.force_authenticate(self.user)
        csv = ("name,document_type,document_number,vat_condition,address,email,active\n"
               "Valid,80,20987654321,1,Street,test@example.com,true\n"
               "Invalid,80,abc,1,Street,test@example.com,true\n")
        response = client.post("/api/clients/import-csv/", {"file": SimpleUploadedFile("clients.csv", csv.encode())})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Client.objects.count(), 1)

    def invoice_input(self):
        scheduled = timezone.now() + timedelta(days=1)
        date = timezone.localtime(scheduled).date().isoformat()
        return {"client": self.customer.pk, "concept": "Nueva factura", "period": date[:7],
                "invoice_type": 6, "net_amount": "100.05", "issue_date": date,
                "service_from": date, "service_to": date, "due_date": date,
                "scheduled_at": scheduled.isoformat()}

    @override_settings(ARCA_CUIT="20123456786")
    def test_api_defaults_to_exempt_and_returns_unchanged_total(self):
        client = APIClient()
        client.force_authenticate(self.user)
        response = client.post("/api/invoices/", self.invoice_input(), format="json")
        self.assertEqual(response.status_code, 201, response.data)
        invoice = Invoice.objects.get(pk=response.data["id"])
        self.assertEqual(invoice.vat_treatment, "exempt")
        self.assertEqual(response.data["vat_amount"], "0.00")
        self.assertEqual(response.data["total_amount"], "100.05")

    @override_settings(ARCA_CUIT="20123456786")
    def test_api_allows_explicit_vat_and_rejects_unknown_treatment(self):
        client = APIClient()
        client.force_authenticate(self.user)
        data = {**self.invoice_input(), "vat_treatment": "wrong"}
        response = client.post("/api/invoices/", data, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("vat_treatment", response.data)
        self.assertEqual(Invoice.objects.count(), 1)
        data["vat_treatment"] = "vat_21"
        response = client.post("/api/invoices/", data, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["vat_amount"], "21.01")
        self.assertEqual(response.data["total_amount"], "121.06")

    def test_worker_emits_exempt_request_by_default(self):
        process_invoice(self.invoice.pk, self.arca)
        detail = self.arca.authorize.call_args.args[2]
        self.assertEqual(detail["ImpOpEx"], "100.00")
        self.assertEqual(detail["ImpNeto"], "0.00")
        self.assertNotIn("Iva", detail)

    def test_reserved_tax_request_is_not_recomputed_on_retry(self):
        self.invoice.vat_treatment = "vat_21"
        self.invoice.save()
        self.arca.authorize.side_effect = TimeoutError()
        process_invoice(self.invoice.pk, self.arca)
        self.invoice.refresh_from_db()
        original = self.invoice.request_payload
        self.assertEqual(original["ImpIVA"], "21.00")
        # Even a change outside the immutable API cannot rewrite an already reserved request.
        Invoice.objects.filter(pk=self.invoice.pk).update(vat_treatment="exempt")
        self.arca.authorize.side_effect = None
        self.arca.authorize.return_value = {"CAE": "12345678901234", "CAEFchVto": "20261113"}
        process_invoice(self.invoice.pk, self.arca)
        self.assertEqual(self.arca.authorize.call_args.args[2], original)
        from .serializers import InvoiceSerializer
        self.invoice.refresh_from_db()
        self.assertEqual(InvoiceSerializer(self.invoice).data["total_amount"], "121.00")

    def test_pdf_uses_frozen_exemption_and_tax_amounts(self):
        import io
        from pypdf import PdfReader
        from .pdf import invoice_pdf
        self.invoice.issuer_snapshot = {"cuit": "20123456786", "name": "Kairos", "address": "Test",
                                        "vat": "Responsable inscripto", "iibb": "Test", "start_date": "2020-01-01"}
        self.invoice.customer_snapshot.update(name="Cliente", address="Test")
        self.invoice.cae, self.invoice.cae_expiry, self.invoice.number = "12345678901234", "20261113", 1
        for treatment, label, total in [("exempt", "Importe exento", "100.00"), ("vat_21", "Neto gravado", "121.00")]:
            with self.subTest(treatment=treatment):
                from .services import detail_for
                self.invoice.vat_treatment = treatment
                self.invoice.request_payload = detail_for(self.invoice, 1)
                # PDF must use the request, not even the mutable in-memory classification.
                self.invoice.vat_treatment = "vat_21" if treatment == "exempt" else "exempt"
                result = invoice_pdf(self.invoice)
                self.assertTrue(result.startswith(b"%PDF"))
                document = PdfReader(io.BytesIO(result))
                self.assertEqual(len(document.pages), 3)
                for index, copy in enumerate(["ORIGINAL", "DUPLICADO", "TRIPLICADO"]):
                    text = document.pages[index].extract_text()
                    self.assertIn(copy, text)
                    self.assertIn(label, text)
                    self.assertIn(total.replace(".", ","), text)
                    self.assertIn(self.invoice.cae, text)
                    self.assertIn("HOMOLOGACIÓN - SIN VALIDEZ FISCAL", text)
                self.assertEqual(invoice_pdf(self.invoice), result)

    def test_document_name_uses_frozen_client_service_month_and_fiscal_number(self):
        from .documents import invoice_filename
        self.invoice.customer_snapshot["name"] = "YEHUIN"
        self.invoice.period, self.invoice.invoice_type = "2026-10", 1
        self.invoice.point_of_sale, self.invoice.number = 2, 1382
        self.customer.name = "Nombre cambiado"
        self.customer.save()
        self.assertEqual(invoice_filename(self.invoice), "YEHUIN OCTUBRE A-00002-00001382.pdf")
        self.invoice.customer_snapshot["name"] = '../Cliente/"especial"\n'
        filename = invoice_filename(self.invoice)
        self.assertNotIn("/", filename)
        self.assertNotIn('"', filename)
        self.assertNotIn("\n", filename)
