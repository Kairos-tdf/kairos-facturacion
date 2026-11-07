"""Session authentication. Registration creates an inactive, unprivileged account."""
import hashlib
from datetime import timedelta
from django.contrib.auth import authenticate, login, logout, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction, IntegrityError
from django.utils import timezone
from django.http import JsonResponse
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.views.decorators.debug import sensitive_post_parameters
from rest_framework import serializers
from rest_framework.exceptions import Throttled, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import AuthRateBucket
from .audit import record


def csrf_failure(request, reason=""):
    return JsonResponse({"detail": "No se pudo verificar la seguridad de la sesión. Recargá la página y volvé a intentar."}, status=403)


def rate_limit(request, scope, limit):
    # Only Nginx exposes the backend and supplies X-Real-IP on the private network.
    address = request.META.get("HTTP_X_REAL_IP") or request.META.get("REMOTE_ADDR", "unknown")
    key = hashlib.sha256(f"{scope}:{address}".encode()).hexdigest()
    now = timezone.now()
    with transaction.atomic():
        bucket, _ = AuthRateBucket.objects.get_or_create(key=key, defaults={"window_start": now})
        bucket = AuthRateBucket.objects.select_for_update().get(pk=bucket.pk)
        if bucket.window_start < now - timedelta(minutes=15):
            bucket.window_start, bucket.attempts = now, 0
        blocked = bucket.attempts >= limit
        if not blocked:
            bucket.attempts += 1
            bucket.save()
    if blocked:
        raise Throttled(wait=900, detail="Demasiados intentos. Esperá 15 minutos antes de volver a intentar.")


def user_data(user):
    if not user.is_authenticated:
        return {"authenticated": False, "user": None}
    return {"authenticated": True, "user": {"id": user.pk, "username": user.username,
        "name": user.get_full_name() or user.username, "can_operate": user.has_perm("billing.operate_billing"),
        "can_review": user.has_perm("billing.review_billing"), "is_staff": user.is_staff}}


@method_decorator(ensure_csrf_cookie, name="dispatch")
class SessionView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response(user_data(request.user))


@method_decorator(csrf_protect, name="dispatch")
@method_decorator(sensitive_post_parameters("password"), name="dispatch")
class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        rate_limit(request, "login", 20)
        username = serializers.CharField(max_length=150).run_validation(request.data.get("username"))
        password = serializers.CharField(max_length=256, trim_whitespace=False).run_validation(request.data.get("password"))
        user = authenticate(request, username=username, password=password)
        if user is None:
            raise ValidationError("Usuario o contraseña incorrectos, o cuenta pendiente de activación.")
        login(request, user)
        record(user, "user.login", user)
        return Response(user_data(user))


class RegistrationSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150, validators=[UnicodeUsernameValidator()])
    name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(max_length=256, trim_whitespace=False, write_only=True)

    def validate(self, data):
        User = get_user_model()
        if User.objects.filter(username__iexact=data["username"]).exists():
            raise ValidationError("Ese nombre de usuario no está disponible.")
        candidate = User(username=data["username"], email=data["email"], first_name=data["name"])
        try:
            validate_password(data["password"], candidate)
        except DjangoValidationError as error:
            raise ValidationError({"password": error.messages}) from None
        return data


@method_decorator(csrf_protect, name="dispatch")
@method_decorator(sensitive_post_parameters("password"), name="dispatch")
class SignupView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        rate_limit(request, "signup", 6)
        serializer = RegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            with transaction.atomic():
                user = get_user_model().objects.create_user(username=data["username"], email=data["email"], first_name=data["name"], password=data["password"], is_active=False)
                record(None, "user.registration_requested", user)
        except IntegrityError:
            raise ValidationError("Ese nombre de usuario no está disponible.") from None
        return Response({"detail": "Solicitud registrada. Un administrador debe activar tu cuenta y asignarte permisos.", "pending_approval": True}, status=201)


@method_decorator(csrf_protect, name="dispatch")
class LogoutView(APIView):
    def post(self, request):
        record(request.user, "user.logout", request.user)
        logout(request)
        return Response({"authenticated": False})
