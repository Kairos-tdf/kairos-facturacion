"""Verify changing the default cannot reclassify existing fiscal operations."""
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase
from django.utils import timezone


class VatMigrationTests(TransactionTestCase):
    def test_existing_pending_and_reserved_invoices_keep_21_percent(self):
        executor = MigrationExecutor(connection)
        executor.migrate([("billing", "0001_initial")])
        try:
            old_apps = executor.loader.project_state([("billing", "0001_initial")]).apps
            User = old_apps.get_model("auth", "User")
            Client = old_apps.get_model("billing", "Client")
            Invoice = old_apps.get_model("billing", "Invoice")
            user = User.objects.create(username="migration-test")
            customer = Client.objects.create(name="Test", document_type=80, document_number="20123456786",
                vat_condition=1, address="Test", email="test@example.com")
            date = timezone.localdate()
            for status in ["pending", "uncertain", "authorized"]:
                Invoice.objects.create(client=customer, concept=status, period=date.strftime("%Y-%m"),
                    invoice_type=6, point_of_sale=1, net_amount="100.00", issue_date=date,
                    service_from=date, service_to=date, due_date=date, scheduled_at=timezone.now(),
                    created_by=user, status=status, request_payload={"ImpIVA": "21.00"} if status != "pending" else {})
            executor = MigrationExecutor(connection)
            executor.migrate([("billing", "0002_invoice_vat_treatment")])
            new_apps = executor.loader.project_state([("billing", "0002_invoice_vat_treatment")]).apps
            UpdatedInvoice = new_apps.get_model("billing", "Invoice")
            self.assertEqual(set(UpdatedInvoice.objects.values_list("vat_treatment", flat=True)), {"vat_21"})
            self.assertEqual(UpdatedInvoice.objects.get(status="uncertain").request_payload, {"ImpIVA": "21.00"})
            self.assertEqual(UpdatedInvoice._meta.get_field("vat_treatment").default, "exempt")
        finally:
            # Always restore the schema for the rest of Django's suite, even on failure.
            executor = MigrationExecutor(connection)
            executor.migrate(executor.loader.graph.leaf_nodes())
