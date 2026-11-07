"""Plain-text templates with an explicit variable allowlist; no template code executes."""
import re
from rest_framework.exceptions import ValidationError
from .domain import calculate_amounts
from .pdf import amount

VARIABLES = {"cliente", "periodo", "total", "numero", "vencimiento", "concepto"}
TOKEN = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")
DEFAULT_SUBJECT = "Kairos - Factura {{numero}} - {{periodo}}"
DEFAULT_BODY = "Hola {{cliente}},\n\nAdjuntamos la factura {{numero}}, correspondiente al período {{periodo}}.\nImporte total: {{total}}.\n\nSaludos,\nKairos"
FOOTER = "\n\nEste comprobante fue emitido en HOMOLOGACIÓN y NO tiene validez fiscal.\nNo corresponde realizar ningún pago por esta prueba.\n"


def validate_content(subject, body):
    if len(subject) > 180 or len(body) > 10000:
        raise ValidationError("Máximo 180 caracteres en asunto y 10.000 en mensaje.")
    if any(char in subject for char in "\r\n\x00") or "\x00" in body:
        raise ValidationError("El asunto no puede contener saltos de línea ni caracteres de control.")
    for text in (subject, body):
        unknown = set(TOKEN.findall(text)) - VARIABLES
        if unknown or "{{" in TOKEN.sub("", text) or "}}" in TOKEN.sub("", text):
            raise ValidationError("Variables permitidas: " + ", ".join(sorted(VARIABLES)))


def render_content(subject, body, context):
    subject, body = subject or DEFAULT_SUBJECT, body or DEFAULT_BODY
    validate_content(subject, body)
    def replace(match):
        value = str(context[match.group(1)])
        return value
    rendered_subject = TOKEN.sub(replace, subject)
    # Customer names and concepts can contain newlines, but never enter headers verbatim.
    rendered_subject = " ".join(rendered_subject.splitlines())
    return {"subject": "[PRUEBA - SIN VALIDEZ FISCAL] " + rendered_subject,
            "body": TOKEN.sub(replace, body) + FOOTER}


def invoice_context(invoice):
    total = invoice.request_payload.get("ImpTotal") or calculate_amounts(invoice.net_amount, invoice.vat_treatment)["total"]
    letter = "A" if invoice.invoice_type == 1 else "B"
    number = f"{letter} {invoice.point_of_sale:05}-{invoice.number:08}" if invoice.number else "(número pendiente)"
    return {"cliente": invoice.customer_snapshot["name"], "periodo": invoice.period,
            "total": f"ARS {amount(total)}", "numero": number,
            "vencimiento": invoice.due_date.strftime("%d/%m/%Y"), "concepto": invoice.concept}
