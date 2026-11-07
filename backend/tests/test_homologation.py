"""Explicit opt-in real test, read-only. Never runs on default test commands."""
import os
import unittest
from billing.arca import ArcaClient


@unittest.skipUnless(os.getenv("RUN_ARCA_SANDBOX") == "1", "Requiere RUN_ARCA_SANDBOX=1 y credenciales propias")
class HomologationTest(unittest.TestCase):
    def test_wsaa_and_last_authorized(self):
        client = ArcaClient.from_environment()
        last = client.last_number(int(os.getenv("ARCA_POINT_OF_SALE", "1")), 6)
        self.assertGreaterEqual(last, 0)
