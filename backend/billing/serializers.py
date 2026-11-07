import re
from django.conf import settings
from django.utils import timezone
from rest_framework import serializers
from .models import Client, Invoice, InvoiceBatch, RecurringPlan, RecurringAmount, RecurringRun, AuditEvent, BillingAlert, EmailTemplate
from .messages import validate_content
from .domain import calculate_amounts
from .validation import issuer_data, missing_data


class ClientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Client
        fields = "__all__"

    def validate(self, data):
        number = data.get("document_number", "")
        kind = data.get("document_type")
        if kind == 99 and (number != "0" or data.get("vat_condition") != 5):
            raise serializers.ValidationError("Consumidor final sin identificar requiere documento 0 y condición IVA 5.")
        if not number.isdigit() or (kind == 80 and len(number) != 11) or (kind == 96 and not 7 <= len(number) <= 8):
            raise serializers.ValidationError("Documento inválido: CUIT de 11 dígitos o DNI de 7/8 dígitos.")
        if not data.get("vat_condition", 0) > 0:
            raise serializers.ValidationError("Indicar código ARCA de condición frente al IVA.")
        return data


class InvoiceSerializer(serializers.ModelSerializer):
    # Defaults must also be available to DRF's conditional uniqueness validator.
    source = serializers.CharField(max_length=40, default="manual")
    external_id = serializers.CharField(max_length=100, default="", allow_blank=True)
    vat_amount = serializers.SerializerMethodField()
    total_amount = serializers.SerializerMethodField()
    archive_status = serializers.SerializerMethodField()
    drive_url = serializers.SerializerMethodField()
    archive_error = serializers.SerializerMethodField()
    email_status = serializers.SerializerMethodField()
    email_error = serializers.SerializerMethodField()
    email_recipient = serializers.SerializerMethodField()

    def get_email_status(self, invoice):
        delivery = getattr(invoice, "delivery", None)
        return delivery.status if delivery else "pending"

    def get_email_error(self, invoice):
        delivery = getattr(invoice, "delivery", None)
        return delivery.last_error if delivery else ""

    def get_email_recipient(self, invoice):
        delivery = getattr(invoice, "delivery", None)
        return delivery.recipient if delivery else ""

    def get_archive_error(self, invoice):
        archive = getattr(invoice, "archive", None)
        return archive.last_error if archive else ""

    def get_archive_status(self, invoice):
        archive = getattr(invoice, "archive", None)
        return archive.status if archive else "pending"

    def get_drive_url(self, invoice):
        archive = getattr(invoice, "archive", None)
        return archive.drive_url if archive else ""

    def get_vat_amount(self, invoice):
        if invoice.request_payload:
            return invoice.request_payload["ImpIVA"]
        return str(calculate_amounts(invoice.net_amount, invoice.vat_treatment)["vat"])

    def get_total_amount(self, invoice):
        if invoice.request_payload:
            return invoice.request_payload["ImpTotal"]
        return str(calculate_amounts(invoice.net_amount, invoice.vat_treatment)["total"])

    class Meta:
        model = Invoice
        fields = "__all__"
        read_only_fields = ["customer_snapshot", "issuer_snapshot", "point_of_sale", "status", "number", "request_payload",
                            "cae", "cae_expiry", "observations", "last_error", "attempts", "created_by", "created_at", "updated_at", "batch"]

    def validate(self, data):
        if not (len(settings.ARCA_CUIT) == 11 and settings.ARCA_CUIT.isdigit()):
            raise serializers.ValidationError("Configurar ARCA_CUIT del emisor antes de programar facturas.")
        validate_content(data.get("email_subject", ""), data.get("email_body", ""))
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", data["period"]):
            raise serializers.ValidationError("Período esperado: YYYY-MM.")
        if data["net_amount"] <= 0 or data["service_from"] > data["service_to"]:
            raise serializers.ValidationError("Importe o período de servicio inválido.")
        if data["due_date"] < data["service_to"]:
            raise serializers.ValidationError("Vencimiento anterior al fin del servicio.")
        if timezone.localtime(data["scheduled_at"]).date() != data["issue_date"]:
            raise serializers.ValidationError("La fecha de emisión debe coincidir con la fecha local programada.")
        if not data["client"].active:
            raise serializers.ValidationError("El cliente está inactivo.")
        errors = missing_data(issuer_data(), dict(ClientSerializer(data["client"]).data))
        if errors:
            raise serializers.ValidationError({"missing_data": errors})
        if data["invoice_type"] == 1 and data["client"].document_type != 80:
            raise serializers.ValidationError("Factura A requiere CUIT del receptor.")
        hours, rate = data.get("hours"), data.get("hourly_rate")
        if (hours is None) != (rate is None):
            raise serializers.ValidationError("Informar horas y tarifa juntas.")
        if hours is not None:
            from .domain import money
            if hours <= 0 or rate <= 0 or money(hours * rate) != data["net_amount"]:
                raise serializers.ValidationError("El neto debe coincidir con horas por tarifa.")
        return data

    def create(self, validated_data):
        customer = ClientSerializer(validated_data["client"]).data
        issuer = issuer_data()
        return super().create({**validated_data, "customer_snapshot": dict(customer), "issuer_snapshot": issuer,
                               "point_of_sale": settings.ARCA_POINT_OF_SALE})


class BatchSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceBatch
        fields = "__all__"
        read_only_fields = ["status", "created_by", "approved_by", "approved_at", "created_at"]


class RecurringAmountSerializer(serializers.ModelSerializer):
    class Meta:
        model = RecurringAmount
        fields = ["id", "period", "net_amount", "approved_at"]
        read_only_fields = ["approved_at"]

    def validate_period(self, value):
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", value):
            raise serializers.ValidationError("Usar período YYYY-MM.")
        return value

    def validate_net_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("El importe debe ser positivo.")
        return value


class RecurringPlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = RecurringPlan
        fields = "__all__"
        read_only_fields = ["created_by", "last_error"]

    def validate(self, data):
        validate_content(data.get("email_subject", getattr(self.instance, "email_subject", "")), data.get("email_body", getattr(self.instance, "email_body", "")))
        def value(key):
            defaults = {"billing_day": 1, "due_days": 10, "amount_mode": "fixed", "active": False}
            return data.get(key, getattr(self.instance, key, defaults.get(key)))
        if not 1 <= value("billing_day") <= 31:
            raise serializers.ValidationError("Día de facturación entre 1 y 31.")
        if value("due_days") > 365:
            raise serializers.ValidationError("Plazo de pago máximo: 365 días.")
        if value("amount_mode") == "fixed" and (value("fixed_net_amount") is None or value("fixed_net_amount") <= 0):
            raise serializers.ValidationError("Una regla fija requiere importe positivo.")
        if value("active") and not value("client").active:
            raise serializers.ValidationError("No se puede activar una regla de un cliente inactivo.")
        if value("active"):
            errors = missing_data(issuer_data(), dict(ClientSerializer(value("client")).data))
            if errors:
                raise serializers.ValidationError({"missing_data": errors})
        return data


class AuditSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditEvent
        fields = "__all__"


class AlertSerializer(serializers.ModelSerializer):
    class Meta:
        model = BillingAlert
        fields = "__all__"


class EmailTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmailTemplate
        fields = "__all__"
        read_only_fields = ["created_by", "updated_at"]

    def validate(self, data):
        validate_content(data.get("subject", getattr(self.instance, "subject", "")), data.get("body", getattr(self.instance, "body", "")))
        return data
