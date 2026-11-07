"""Offline SOAP contract tests. Run with unittest; do not require credentials."""
import unittest
from unittest.mock import Mock, patch
from billing.arca import ArcaClient, ArcaError, Rejected
from billing.domain import build_detail, matches_authorized


def example():
    return {"net_amount": "100.05", "vat_treatment": "vat_21", "invoice_type": 6, "customer_snapshot": {
        "document_type": 80, "document_number": "20123456786", "vat_condition": 1},
        "issue_date": "2026-11-03", "service_from": "2026-11-01", "service_to": "2026-11-03", "due_date": "2026-11-10"}


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.soap = Mock()
        self.client = ArcaClient(self.soap, {"Token": "test", "Sign": "test", "Cuit": 20123456786})

    def test_decimal_vat_and_mandatory_condition(self):
        detail = build_detail(example(), 4)
        self.assertEqual(detail["ImpIVA"], "21.01")
        self.assertEqual(detail["ImpTotal"], "121.06")
        self.assertEqual(detail["CondicionIVAReceptorId"], 1)
        self.assertEqual(detail["Concepto"], 2)

    def test_default_is_exempt_for_a_and_b(self):
        for kind in (1, 6):
            invoice = {**example(), "invoice_type": kind}
            del invoice["vat_treatment"]
            with self.subTest(kind=kind):
                detail = build_detail(invoice, 1)
                self.assertEqual(detail["ImpNeto"], "0.00")
                self.assertEqual(detail["ImpOpEx"], "100.05")
                self.assertEqual(detail["ImpIVA"], "0.00")
                self.assertEqual(detail["ImpTotal"], "100.05")
                self.assertEqual(detail["ImpTotConc"], "0.00")
                self.assertNotIn("Iva", detail)
                # Service exemption must not overwrite the customer's tax status.
                self.assertEqual(detail["CondicionIVAReceptorId"], 1)

    def test_explicit_exemption_does_not_emit_a_zero_rate(self):
        detail = build_detail({**example(), "vat_treatment": "exempt"}, 1)
        self.assertNotIn("Iva", detail)
        self.assertEqual(detail["ImpOpEx"], detail["ImpTotal"])

    def test_unknown_tax_treatment_is_rejected(self):
        for value in (None, "", "vat_0", "garbage"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                build_detail({**example(), "vat_treatment": value}, 1)

    def test_taxed_request_has_correct_arca_rate_and_base(self):
        detail = build_detail(example(), 1)
        self.assertEqual(detail["ImpOpEx"], "0.00")
        self.assertEqual(detail["ImpNeto"], "100.05")
        self.assertEqual(detail["Iva"], {"AlicIva": [{"Id": 5, "BaseImp": "100.05", "Importe": "21.01"}]})

    def test_exempt_and_taxed_reconciliation_cannot_be_confused(self):
        exempt = build_detail({**example(), "vat_treatment": "exempt", "net_amount": "121.06"}, 1)
        taxed = build_detail(example(), 1)
        remote = {**exempt, "Resultado": "A", "CodAutorizacion": "12345678901234"}
        self.assertEqual(taxed["ImpTotal"], exempt["ImpTotal"])
        self.assertFalse(matches_authorized(taxed, remote))

    def test_reject_negative_or_invalid_service_dates(self):
        for changes in [{"net_amount": "-1"}, {"service_from": "2026-12-01"}, {"due_date": "2026-10-01"}, {"invoice_type": 11}]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                build_detail({**example(), **changes}, 1)

    def test_approved_response_and_request_envelope(self):
        self.soap.FECAESolicitar.return_value = {"FeDetResp": {"FECAEDetResponse": [
            {"Resultado": "A", "CAE": "12345678901234", "CAEFchVto": "20261113"}]}}
        detail = build_detail(example(), 1)
        self.assertEqual(self.client.authorize(1, 6, detail)["CAE"], "12345678901234")
        sent = self.soap.FECAESolicitar.call_args.kwargs["FeCAEReq"]
        self.assertEqual(sent["FeCabReq"], {"CantReg": 1, "PtoVta": 1, "CbteTipo": 6})
        self.assertEqual(sent["FeDetReq"]["FECAEDetRequest"], [detail])

    def test_explicit_rejection(self):
        self.soap.FECAESolicitar.return_value = {"FeDetResp": {"FECAEDetResponse": [{"Resultado": "R"}]}}
        with self.assertRaises(Rejected):
            self.client.authorize(1, 6, build_detail(example(), 1))

    def test_unknown_response_is_uncertain(self):
        self.soap.FECAESolicitar.return_value = {"Errors": {"Err": [{"Code": 500}]}}
        with self.assertRaises(ArcaError):
            self.client.authorize(1, 6, build_detail(example(), 1))

    def test_consult_absence_only_for_documented_code(self):
        self.soap.FECompConsultar.return_value = {"Errors": {"Err": [{"Code": 602}]}}
        self.assertIsNone(self.client.consult(1, 6, 1))
        self.soap.FECompConsultar.return_value = {"Errors": {"Err": [{"Code": 600}]}}
        with self.assertRaises(ArcaError):
            self.client.consult(1, 6, 1)

    def test_reconcile_checks_identity_and_amounts(self):
        detail = build_detail(example(), 1)
        remote = {**detail, "Resultado": "A", "CodAutorizacion": "12345678901234"}
        self.assertTrue(matches_authorized(detail, remote))
        for key, value in [("DocNro", 999), ("ImpTotal", "1"), ("FchServHasta", "20260101"), ("CodAutorizacion", "")]:
            self.assertFalse(matches_authorized(detail, {**remote, key: value}))

    @patch.dict("os.environ", {"ARCA_CUIT": "", "ARCA_CERT": "", "ARCA_KEY": ""})
    def test_missing_credentials_stops_before_network(self):
        with patch("billing.arca.soap_client") as client:
            with self.assertRaises(ArcaError):
                ArcaClient.from_environment()
            client.assert_not_called()


if __name__ == "__main__":
    unittest.main()
