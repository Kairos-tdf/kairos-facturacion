"""Document names are based on frozen client data and the service period."""
import re

MONTHS = ("", "ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO", "JULIO", "AGOSTO", "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE")


def invoice_filename(invoice):
    name = invoice.customer_snapshot.get("name") or "CLIENTE"
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", name)
    name = " ".join(name.split()).strip(" .").upper()[:90] or "CLIENTE"
    month = MONTHS[int(invoice.period.split("-")[1])]
    letter = "A" if invoice.invoice_type == 1 else "B"
    return f"{name} {month} {letter}-{invoice.point_of_sale:05}-{invoice.number:08}.pdf"
