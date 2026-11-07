"""Required billing data: no guessed values and no calls to external services."""
from datetime import date
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email


def issuer_data():
    return {"cuit": settings.ARCA_CUIT, "name": settings.ISSUER_NAME, "address": settings.ISSUER_ADDRESS,
            "vat": settings.ISSUER_IVA, "iibb": settings.ISSUER_IIBB, "start_date": settings.ISSUER_START_DATE}


def missing_data(issuer, customer):
    errors = []
    for field, label in [("cuit", "CUIT"), ("name", "razón social"), ("address", "domicilio"),
                         ("vat", "condición IVA"), ("iibb", "Ingresos Brutos"), ("start_date", "inicio de actividades")]:
        if not str(issuer.get(field) or "").strip():
            errors.append(f"Emisor: falta {label}.")
    cuit = str(issuer.get("cuit", ""))
    if len(cuit) != 11 or not cuit.isdigit():
        errors.append("Emisor: CUIT inválido.")
    if issuer.get("start_date"):
        try:
            if date.fromisoformat(issuer["start_date"]) > date.today():
                raise ValueError()
        except (ValueError, TypeError):
            errors.append("Emisor: inicio de actividades inválido (YYYY-MM-DD).")
    for field, label in [("name", "nombre"), ("address", "domicilio"), ("email", "correo"),
                         ("document_number", "documento"), ("vat_condition", "condición IVA")]:
        if not str(customer.get(field) or "").strip():
            errors.append(f"Cliente: falta {label}.")
    try:
        validate_email(customer.get("email", ""))
    except ValidationError:
        errors.append("Cliente: correo inválido.")
    return errors
