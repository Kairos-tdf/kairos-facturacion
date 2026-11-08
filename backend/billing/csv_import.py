"""Strict CSV parsing shared by both imports; never authorizes invoices."""
import csv
import io
from rest_framework.exceptions import ValidationError


def read_csv(upload, columns, limit=500, optional_columns=()):
    if not upload or upload.size > 2_000_000:
        raise ValidationError("Adjuntar un CSV UTF-8 de hasta 2 MB.")
    try:
        text = upload.read().decode("utf-8-sig")
        delimiter = ";" if ";" in text.splitlines()[0] else ","
        reader = csv.DictReader(io.StringIO(text), delimiter=delimiter, strict=True)
        rows = list(reader)
    except (UnicodeError, csv.Error, IndexError):
        raise ValidationError("CSV inválido. Usar UTF-8 y separador coma o punto y coma.") from None
    headers = reader.fieldnames or []
    extras = headers[len(columns):]
    if headers[:len(columns)] != columns or len(headers) != len(set(headers)) or not set(extras).issubset(optional_columns) or not 1 <= len(rows) <= limit:
        raise ValidationError(f"Columnas obligatorias, en orden: {', '.join(columns)}. Opcionales al final: {', '.join(optional_columns) or 'ninguna'}. Entre 1 y {limit} filas. Consultá Ver formato y ejemplo.")
    for index, row in enumerate(rows, 2):
        if None in row or any(value is None for value in row.values()):
            raise ValidationError(f"Fila {index}: cantidad de columnas incorrecta.")
    return [{key: value.strip() for key, value in row.items()} for row in rows]


CLIENT_COLUMNS = ["name", "document_type", "document_number", "vat_condition", "address", "email", "active"]
INVOICE_COLUMNS = ["document_type", "document_number", "concept", "period", "invoice_type", "net_amount", "vat_treatment", "service_from", "service_to", "due_date"]
INVOICE_OPTIONAL_COLUMNS = ["hours", "hourly_rate", "service_location", "contract_reference", "payment_terms"]
