from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient
from .models import AuthRateBucket, AuditEvent


class SessionAuthTests(TestCase):
    def setUp(self):
        self.api = APIClient(enforce_csrf_checks=True)
        self.password = "Prueba-Sesion-4839!"
        self.user = User.objects.create_user("operador", "operador@example.com", self.password)

    def csrf(self):
        response = self.api.get("/api/session/")
        self.assertEqual(response.status_code, 200)
        return {"HTTP_X_CSRFTOKEN": self.api.cookies["csrftoken"].value}

    def test_anonymous_session_and_csrf_cookie(self):
        self.csrf()
        self.assertFalse(self.api.get("/api/session/").data["authenticated"])
        self.assertEqual(self.api.get("/api/invoices/").status_code, 403)

    def test_login_and_signup_require_csrf_even_when_anonymous(self):
        for path in ["login", "signup"]:
            response = self.api.post(f"/api/{path}/", {"username": "operador", "password": self.password}, format="json")
            self.assertEqual(response.status_code, 403)

    def test_login_session_rotation_and_logout(self):
        headers = self.csrf()
        response = self.api.post("/api/login/", {"username": "operador", "password": self.password}, format="json", **headers)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(self.api.get("/api/session/").data["authenticated"])
        self.assertFalse(response.data["user"]["can_operate"])
        self.assertTrue(AuditEvent.objects.filter(action="user.login").exists())
        response = self.api.post("/api/logout/", {}, format="json", **self.csrf())
        self.assertEqual(response.status_code, 200)
        self.assertFalse(self.api.get("/api/session/").data["authenticated"])

    def test_registration_cannot_grant_itself_access(self):
        response = self.api.post("/api/signup/", {"username": "nuevo", "name": "Nuevo Usuario", "email": "nuevo@example.com", "password": "Combinacion-5284!azul", "is_staff": True, "is_superuser": True, "is_active": True}, format="json", **self.csrf())
        self.assertEqual(response.status_code, 201, response.data)
        user = User.objects.get(username="nuevo")
        self.assertFalse(user.is_active)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertFalse(user.groups.exists())
        self.assertFalse(user.user_permissions.exists())
        self.assertNotEqual(user.password, "Combinacion-5284!azul")
        response = self.api.post("/api/login/", {"username": "nuevo", "password": "Combinacion-5284!azul"}, format="json", **self.csrf())
        self.assertEqual(response.status_code, 400)

    def test_weak_password_is_rejected(self):
        response = self.api.post("/api/signup/", {"username": "nuevo", "name": "Nuevo", "email": "nuevo@example.com", "password": "12345678"}, format="json", **self.csrf())
        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.filter(username="nuevo").exists())

    def test_rate_limit_is_persisted_in_database(self):
        headers = self.csrf()
        self.api.post("/api/login/", {"username": "x", "password": "x"}, format="json", **headers)
        AuthRateBucket.objects.update(attempts=20)
        response = self.api.post("/api/login/", {"username": "x", "password": "x"}, format="json", **headers)
        self.assertEqual(response.status_code, 429)

    def test_loopback_origin_with_nonstandard_port_is_allowed(self):
        headers = self.csrf()
        response = self.api.post("/api/login/", {"username": "operador", "password": self.password}, format="json", HTTP_HOST="127.0.0.1:8081", HTTP_ORIGIN="http://127.0.0.1:8081", **headers)
        self.assertEqual(response.status_code, 200, response.content)

    def test_untrusted_origin_stays_blocked_and_returns_readable_json(self):
        response = self.api.post("/api/login/", {"username": "operador", "password": self.password}, format="json", HTTP_HOST="127.0.0.1:8081", HTTP_ORIGIN="http://untrusted.example", **self.csrf())
        self.assertEqual(response.status_code, 403)
        self.assertIn("Recargá la página", response.json()["detail"])
