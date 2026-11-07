from datetime import datetime, timedelta, time
from unittest.mock import Mock, patch
from django.contrib.auth.models import User, Permission
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework.exceptions import ValidationError
from .batches import create_batch, approve_batch
from .models import Client, Invoice, InvoiceBatch, RecurringPlan, RecurringAmount, RecurringRun, BillingAlert, AuditEvent
from .recurring import generate_due_plans, month_date
from .operations import cancel, correct, reconcile
from .services import process_invoice


@override_settings(ARCA_CUIT="20123456786", ISSUER_NAME="Kairos", ISSUER_ADDRESS="Prueba", ISSUER_IVA="Responsable inscripto", ISSUER_IIBB="Test", ISSUER_START_DATE="2020-01-01")
class PlanningTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser("planner", "test@example.com", "test-only")
        self.customer = Client.objects.create(name="Test", document_type=80, document_number="20987654321", vat_condition=1, address="Prueba", email="test@example.com")
        self.now = timezone.now()
        self.date = timezone.localtime(self.now).date()

    def item(self, concept="Servicio"):
        return {"client": self.customer.pk, "concept": concept, "period": self.date.strftime("%Y-%m"),
            "invoice_type": 1, "net_amount": "100.00", "vat_treatment": "exempt", "issue_date": self.date.isoformat(),
            "service_from": self.date.isoformat(), "service_to": self.date.isoformat(), "due_date": self.date.isoformat()}

    def test_approval_is_atomic_and_idempotent(self):
        batch = create_batch("Lote", self.now, [self.item(), self.item("Otro servicio")], self.user)
        self.assertFalse(Invoice.objects.exists())
        approve_batch(batch.pk, self.user)
        approve_batch(batch.pk, self.user)
        self.assertEqual(Invoice.objects.count(), 2)
        self.assertEqual(AuditEvent.objects.filter(action="batch.approved").count(), 1)

    def test_invalid_member_prevents_draft_and_emission(self):
        with self.assertRaises(ValidationError):
            create_batch("Lote", self.now, [self.item(), {**self.item("Otro"), "net_amount": ""}], self.user)
        self.assertFalse(InvoiceBatch.objects.exists())
        self.assertFalse(Invoice.objects.exists())

    def test_changes_since_preview_are_revalidated_without_partial_creation(self):
        batch = create_batch("Lote", self.now, [self.item()], self.user)
        self.customer.active = False
        self.customer.save()
        with self.assertRaises(ValidationError):
            approve_batch(batch.pk, self.user)
        self.assertFalse(Invoice.objects.exists())

    def test_month_end_and_year_rollover(self):
        self.assertEqual(month_date(2027, 2, 31).isoformat(), "2027-02-28")
        self.assertEqual(month_date(2028, 2, 31).isoformat(), "2028-02-29")
        self.assertEqual(month_date(2026, 13, 31).isoformat(), "2027-01-31")

    def recurring(self, mode="fixed"):
        return RecurringPlan.objects.create(name="Mensual", client=self.customer, concept="Mensual", invoice_type=1,
            amount_mode=mode, fixed_net_amount="100.00" if mode == "fixed" else None,
            next_run_at=self.now, billing_day=31, billing_time=time(9), active=True, created_by=self.user)

    def test_fixed_recurring_run_is_generated_once(self):
        plan = self.recurring()
        generate_due_plans(self.now + timedelta(seconds=1))
        generate_due_plans(self.now + timedelta(seconds=2))
        self.assertEqual(Invoice.objects.count(), 1)
        self.assertEqual(RecurringRun.objects.get(plan=plan).status, "generated")
        plan.refresh_from_db()
        self.assertGreater(plan.next_run_at, self.now)

    def test_missing_variable_amount_emits_nothing_and_alerts_then_recovers(self):
        plan = self.recurring("variable")
        generate_due_plans(self.now + timedelta(seconds=1))
        self.assertFalse(Invoice.objects.exists())
        self.assertTrue(BillingAlert.objects.filter(key=f"recurring:{plan.pk}", resolved=False).exists())
        run = RecurringRun.objects.get(plan=plan)
        self.assertEqual(run.status, "waiting")
        RecurringAmount.objects.create(plan=plan, period=run.period, net_amount="250.00", approved_by=self.user)
        generate_due_plans(self.now + timedelta(seconds=2))
        self.assertEqual(Invoice.objects.get().net_amount, 250)
        self.assertFalse(BillingAlert.objects.filter(key=f"recurring:{plan.pk}", resolved=False).exists())

    def test_late_recurring_run_pauses_and_alerts(self):
        plan = self.recurring()
        plan.next_run_at = self.now - timedelta(days=2)
        plan.save()
        generate_due_plans(self.now)
        plan.refresh_from_db()
        self.assertFalse(plan.active)
        self.assertFalse(Invoice.objects.exists())
        self.assertTrue(BillingAlert.objects.filter(resolved=False).exists())

    def draft_invoice(self):
        batch = create_batch("Lote", self.now, [self.item()], self.user)
        approve_batch(batch.pk, self.user)
        return batch.invoices.get()

    def test_missing_frozen_data_blocks_before_arca_and_creates_alert(self):
        invoice = self.draft_invoice()
        invoice.customer_snapshot["email"] = ""
        invoice.save()
        with patch("billing.services.ArcaClient.from_environment") as arca:
            process_invoice(invoice.pk)
            arca.assert_not_called()
        invoice.refresh_from_db()
        self.assertEqual(invoice.status, "blocked")
        self.assertTrue(BillingAlert.objects.filter(key=f"invoice:{invoice.pk}").exists())

    def test_missing_issuer_prevents_invoice_creation(self):
        with override_settings(ISSUER_ADDRESS=""):
            with self.assertRaises(ValidationError):
                create_batch("Lote", self.now, [self.item()], self.user)
        self.assertFalse(Invoice.objects.exists())

    @override_settings(EMAIL_ENABLED=True, EMAIL_TEST_RECIPIENT="test@example.com")
    def test_missing_data_prevents_smtp_and_alerts(self):
        from .mailing import deliver_invoice
        invoice = self.draft_invoice()
        invoice.status, invoice.cae = "authorized", "12345678901234"
        invoice.customer_snapshot["address"] = ""
        invoice.save()
        smtp = Mock()
        deliver_invoice(invoice.pk, client=smtp)
        smtp.send.assert_not_called()
        self.assertTrue(BillingAlert.objects.filter(key=f"email:{invoice.pk}", resolved=False).exists())

    def test_cancelled_attempt_releases_business_period_with_audit(self):
        invoice = self.draft_invoice()
        cancel(invoice.pk, self.user, {"reason": "Programación incorrecta"})
        batch = create_batch("Reemplazo", self.now, [self.item()], self.user)
        approve_batch(batch.pk, self.user)
        self.assertEqual(Invoice.objects.exclude(status="cancelled").count(), 1)
        self.assertTrue(AuditEvent.objects.filter(action="invoice.cancelled", actor=self.user).exists())

    def test_reserved_request_cannot_be_corrected_if_it_exists_in_arca(self):
        invoice = self.draft_invoice()
        invoice.status, invoice.number = "rejected", 1
        invoice.save()
        arca = Mock()
        arca.consult.return_value = {"Resultado": "A"}
        with self.assertRaises(ValidationError):
            correct(invoice.pk, self.user, {"reason": "Revisar importe", "net_amount": "200.00"}, client=arca)
        arca.authorize.assert_not_called()

    def test_correction_keeps_previous_data_in_audit(self):
        invoice = self.draft_invoice()
        corrected = correct(invoice.pk, self.user, {"reason": "Ajuste solicitado", "net_amount": "200.00"})
        self.assertEqual(corrected.net_amount, 200)
        event = AuditEvent.objects.get(action="invoice.corrected")
        self.assertEqual(event.details["before"]["input"]["net_amount"], "100.00")

    def test_roles_protect_mutations(self):
        reader = User.objects.create_user("reader")
        reader.user_permissions.add(Permission.objects.get(content_type__app_label="billing", codename="view_invoice"))
        client = APIClient()
        client.force_authenticate(reader)
        self.assertEqual(client.get("/api/invoices/").status_code, 200)
        self.assertEqual(client.post("/api/invoices/", {}).status_code, 403)
