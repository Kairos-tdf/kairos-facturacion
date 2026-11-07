from django.test import TestCase, override_settings
from rest_framework.exceptions import ValidationError
from .test_planning import PlanningTests
from .messages import render_content, validate_content
from .models import EmailTemplate
from .batches import create_batch, approve_batch


@override_settings(ARCA_CUIT="20123456786", ISSUER_NAME="Kairos", ISSUER_ADDRESS="Prueba", ISSUER_IVA="Responsable inscripto", ISSUER_IIBB="Test", ISSUER_START_DATE="2020-01-01")
class MessageTemplateTests(TestCase):
    setUp = PlanningTests.setUp
    item = PlanningTests.item
    def test_template_changes_do_not_change_prepared_invoice(self):
        template = EmailTemplate.objects.create(name="Mensual", subject="Hola {{cliente}}", body="Tu período: {{periodo}}", created_by=self.user)
        batch = create_batch("Mensajes", self.now, [{**self.item(), "email_subject": template.subject, "email_body": template.body}], self.user)
        approve_batch(batch.pk, self.user)
        template.body = "Texto nuevo"
        template.save()
        invoice = batch.invoices.get()
        self.assertEqual(invoice.email_body, "Tu período: {{periodo}}")

    def test_render_preserves_test_warning_and_cleans_customer_header_newlines(self):
        content = render_content("Hola {{cliente}}", "Gracias {{cliente}}", {"cliente": "Cliente\nBcc: oculto@example.com"})
        self.assertNotIn("\n", content["subject"])
        self.assertIn("SIN VALIDEZ FISCAL", content["subject"])
        self.assertIn("NO tiene validez fiscal", content["body"])

    def test_unknown_variables_and_header_injection_are_rejected(self):
        for subject, body in [("Hola\r\nBcc: x@y.com", "Hola"), ("Hola", "{{secreto}}"), ("Hola", "{{cliente.nombre}}")]:
            with self.assertRaises(ValidationError):
                validate_content(subject, body)
