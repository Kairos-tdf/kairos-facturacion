"""One schema for the format guide, downloadable examples and CSV exports."""
import csv
import io
from datetime import timedelta
from django.http import HttpResponse
from django.utils import timezone
from .csv_import import CLIENT_COLUMNS, INVOICE_COLUMNS, INVOICE_OPTIONAL_COLUMNS


def csv_text(columns, rows):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(columns)
    writer.writerows([[row.get(key, "") if row.get(key) is not None else "" for key in columns] for row in rows])
    return stream.getvalue()


def csv_download(columns, rows, filename):
    # CSV downloaded into spreadsheets must not execute user-provided formulas.
    safe_rows = []
    for row in rows:
        safe_rows.append({key: ("'" + value if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")) else value) for key, value in row.items()})
    response = HttpResponse("\ufeff" + csv_text(columns, safe_rows), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def format_guide(kind):
    today = timezone.localdate()
    last = today.replace(day=1) - timedelta(days=1)
    first = last.replace(day=1)
    invoice = {"document_type": "99", "document_number": "0", "concept": "Ejemplo - Abono de limpieza", "period": last.strftime("%Y-%m"), "invoice_type": "6", "net_amount": "150000.00", "vat_treatment": "exempt", "service_from": first.isoformat(), "service_to": last.isoformat(), "due_date": (today + timedelta(days=10)).isoformat(), "hours": "", "hourly_rate": "", "service_location": "Oficinas - sede Centro", "contract_reference": "LIM-001", "payment_terms": "Cuenta corriente"}
    if kind == "clients":
        columns = CLIENT_COLUMNS
        rows = [{"name": "Cliente de ejemplo", "document_type": "99", "document_number": "0", "vat_condition": "5", "address": "Domicilio de ejemplo", "email": "cliente@example.com", "active": "true"}]
        help_text = {
            "name": ("Nombre / razón social", "Texto, hasta 160 caracteres."),
            "document_type": ("Tipo de documento", "80 = CUIT; 96 = DNI; 99 = consumidor final sin identificar."),
            "document_number": ("Número de documento", "Sólo dígitos. Para tipo 99, usar 0. Debe ser único por tipo."),
            "vat_condition": ("Condición frente al IVA", "Código ARCA: por ejemplo 1 responsable inscripto, 5 consumidor final. Tipo 99 requiere 5."),
            "address": ("Domicilio del cliente", "Texto, hasta 240 caracteres. No es el lugar donde se realiza la limpieza."),
            "email": ("Correo", "Una dirección de correo válida."),
            "active": ("Cliente activo", "true o false."),
        }
        optional, limit = [], 5000
    else:
        columns = INVOICE_COLUMNS + INVOICE_OPTIONAL_COLUMNS
        rows = [invoice, {**invoice, "concept": "Ejemplo - Limpieza por horas", "net_amount": "24000.00", "hours": "16.00", "hourly_rate": "1500.00"}]
        help_text = {
            "document_type": ("Tipo de documento del cliente", "80 = CUIT; 96 = DNI; 99 = consumidor final sin identificar."),
            "document_number": ("Documento del cliente", "Debe coincidir con un cliente activo ya cargado. El ejemplo usa el cliente de la plantilla de clientes."),
            "concept": ("Descripción del servicio", "Hasta 200 caracteres. Por ejemplo: Abono mensual de limpieza de oficinas."),
            "period": ("Período", "YYYY-MM, por ejemplo " + last.strftime("%Y-%m") + "."),
            "invoice_type": ("Tipo de factura", "1 = A; 6 = B. La factura A requiere CUIT del cliente."),
            "net_amount": ("Importe neto", "Pesos, sin IVA, positivo, con punto decimal. Por horas debe coincidir con horas × tarifa, redondeado a dos decimales."),
            "vat_treatment": ("IVA", "exempt = exento; vat_21 = agregar 21% al neto. El tratamiento debe estar validado por el contador."),
            "service_from": ("Servicio desde", "Fecha YYYY-MM-DD."),
            "service_to": ("Servicio hasta", "Fecha YYYY-MM-DD, no anterior al inicio."),
            "due_date": ("Vencimiento de pago", "Fecha YYYY-MM-DD, no anterior al fin del servicio en este piloto."),
            "hours": ("Horas", "Opcional. Si se usa, debe ser positivo y completarse también hourly_rate. Vacío = cantidad 1, unidad servicio."),
            "hourly_rate": ("Tarifa por hora", "Opcional, obligatoria si hay horas. Pesos netos por hora, con punto decimal."),
            "service_location": ("Lugar del servicio", "Opcional. Sede o domicilio donde se presta la limpieza; hasta 240 caracteres."),
            "contract_reference": ("Contrato / orden", "Opcional. Referencia del contrato u orden de compra, hasta 100 caracteres."),
            "payment_terms": ("Condición de venta", "Opcional para compatibilidad. Por ejemplo Contado o Cuenta corriente; hasta 120 caracteres. Recomendado completarlo."),
        }
        optional, limit = INVOICE_OPTIONAL_COLUMNS, 500
    return {"columns": [{"key": key, "label": help_text[key][0], "required": key not in optional, "description": help_text[key][1]} for key in columns], "sample_rows": rows, "csv": csv_text(columns, rows), "max_rows": limit, "max_bytes": 2_000_000, "note": "Datos ficticios de ejemplo. Ajustá documentos, importes y fechas antes de usar. Los clientes deben existir antes de importar facturas."}
