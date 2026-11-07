"""Pure billing rules. No Django or network dependencies."""
from decimal import Decimal, ROUND_HALF_UP

VAT_CHOICES = [("exempt", "Exento"), ("vat_21", "IVA 21%")]


def money(value):
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate_amounts(amount, vat_treatment="exempt"):
    """The service amount excludes any added VAT. Exemption is not a 0% rate."""
    base = money(amount)
    if base <= 0:
        raise ValueError("El importe del servicio debe ser positivo.")
    if vat_treatment not in dict(VAT_CHOICES):
        raise ValueError("Tratamiento de IVA inválido.")
    exempt = vat_treatment == "exempt"
    vat = money(0 if exempt else base * Decimal("0.21"))
    return {"taxable": money(0) if exempt else base, "exempt": base if exempt else money(0),
            "vat": vat, "total": base + vat}


def build_detail(invoice, number):
    """MVP: services in ARS, exempt by default or explicitly taxed at 21%."""
    amounts = calculate_amounts(invoice["net_amount"], invoice.get("vat_treatment", "exempt"))
    if invoice["invoice_type"] not in (1, 6):
        raise ValueError("Se requiere importe positivo y comprobante A (1) o B (6).")
    if invoice["service_from"] > invoice["service_to"] or invoice["due_date"] < invoice["service_to"]:
        raise ValueError("El período o vencimiento es inválido.")
    customer = invoice["customer_snapshot"]
    detail = {"Concepto": 2, "DocTipo": customer["document_type"], "DocNro": int(customer["document_number"]),
            "CbteDesde": number, "CbteHasta": number, "CbteFch": invoice["issue_date"].replace("-", ""),
            "FchServDesde": invoice["service_from"].replace("-", ""),
            "FchServHasta": invoice["service_to"].replace("-", ""),
            "FchVtoPago": invoice["due_date"].replace("-", ""),
            "ImpTotal": str(amounts["total"]), "ImpTotConc": "0.00", "ImpNeto": str(amounts["taxable"]),
            "ImpOpEx": str(amounts["exempt"]), "ImpTrib": "0.00", "ImpIVA": str(amounts["vat"]),
            "MonId": "PES", "MonCotiz": "1", "CondicionIVAReceptorId": customer["vat_condition"]}
    if invoice.get("vat_treatment", "exempt") == "vat_21":
        detail["Iva"] = {"AlicIva": [{"Id": 5, "BaseImp": str(amounts["taxable"]), "Importe": str(amounts["vat"])}]}
    return detail


def matches_authorized(detail, remote):
    """Never adopt an occupied number belonging to a different invoice."""
    keys = ("Concepto", "DocTipo", "DocNro", "CbteDesde", "CbteHasta", "CbteFch",
            "FchServDesde", "FchServHasta", "FchVtoPago", "MonId", "CondicionIVAReceptorId")
    amounts = ("ImpTotal", "ImpNeto", "ImpIVA", "ImpTotConc", "ImpOpEx", "ImpTrib", "MonCotiz")
    return (all(str(detail[k]) == str(remote.get(k, "")) for k in keys)
            and all(Decimal(str(detail[k])) == Decimal(str(remote.get(k, "-1"))) for k in amounts)
            and str(remote.get("Resultado")) == "A" and bool(remote.get("CodAutorizacion")))
