"""Monochrome Kairos layout inspired by the supplied standard invoice."""
import base64
import io
import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape

import qrcode
from reportlab.graphics import renderPDF
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.platypus import KeepInFrame, Paragraph, Table, TableStyle
from svglib.svglib import svg2rlg

LOGO = Path(__file__).parent / "assets" / "kairos-logo-bw.svg"
VAT_CONDITIONS = {1: "IVA Responsable Inscripto", 4: "IVA Sujeto Exento", 5: "Consumidor Final",
                  6: "Responsable Monotributo", 7: "Sujeto No Categorizado", 15: "IVA No Alcanzado"}


def amount(value):
    return f"{Decimal(str(value)):,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def formatted_date(value):
    if not value:
        return "No informado"
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    for pattern in ("%Y%m%d", "%Y-%m-%d"):
        try:
            return datetime.strptime(str(value), pattern).strftime("%d/%m/%Y")
        except ValueError:
            pass
    return str(value)


def invoice_pdf(invoice):
    if not invoice.cae or not invoice.number or not invoice.request_payload:
        raise ValueError("Se requiere un comprobante autorizado para generar el PDF.")
    issuer, customer, detail = invoice.issuer_snapshot, invoice.customer_snapshot, invoice.request_payload
    output = io.BytesIO()
    pdf = canvas.Canvas(output, pagesize=A4, invariant=1)
    pdf.setTitle(f"Factura Kairos {invoice.point_of_sale:05}-{invoice.number:08} - HOMOLOGACIÓN")
    pdf.setAuthor("Kairos")
    page_width, _ = A4
    margin, width = 18, page_width - 36
    centre = page_width / 2
    logo = svg2rlg(str(LOGO))
    logo.scale(55 / logo.width, 55 / logo.width)
    letter = "A" if invoice.invoice_type == 1 else "B"
    exempt = Decimal(detail["ImpOpEx"]) > 0 and Decimal(detail["ImpNeto"]) == 0
    qr_data = {"ver": 1, "fecha": invoice.issue_date.isoformat(), "cuit": int(issuer["cuit"]),
        "ptoVta": invoice.point_of_sale, "tipoCmp": invoice.invoice_type, "nroCmp": invoice.number,
        "importe": float(Decimal(detail["ImpTotal"])), "moneda": "PES", "ctz": 1,
        "tipoDocRec": customer["document_type"], "nroDocRec": int(customer["document_number"]),
        "tipoCodAut": "E", "codAut": int(invoice.cae)}
    encoded = base64.b64encode(json.dumps(qr_data, separators=(",", ":")).encode()).decode()
    qr_buffer = io.BytesIO()
    qrcode.make("https://www.arca.gob.ar/fe/qr/?p=" + encoded).save(qr_buffer, format="PNG")
    qr_buffer.seek(0)
    style = ParagraphStyle("body", fontName="Helvetica", fontSize=8.5, leading=11)

    def text(x, y, value, size=8.5, bold=False, align="left"):
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        method = {"left": pdf.drawString, "right": pdf.drawRightString, "center": pdf.drawCentredString}[align]
        method(x, y, str(value))

    def paragraph(x, top, value, paragraph_width, bold=False, max_height=35):
        content = escape(str(value))
        item = Paragraph(f"<b>{content}</b>" if bold else content, style)
        box = KeepInFrame(paragraph_width, max_height, [item], mode="shrink")
        _, height = box.wrapOn(pdf, paragraph_width, max_height)
        box.drawOn(pdf, x, top - height)

    for copy in ("ORIGINAL", "DUPLICADO", "TRIPLICADO"):
        pdf.setStrokeColor(colors.black)
        pdf.setLineWidth(0.5)
        pdf.rect(margin, 802, width, 22)
        text(centre, 809, copy, size=12, bold=True, align="center")
        pdf.rect(margin, 680, width, 122)
        pdf.line(centre, 680, centre, 758)
        pdf.setFillColor(colors.white)
        pdf.rect(centre - 18, 758, 36, 44, fill=1)
        pdf.setFillColor(colors.black)
        text(centre, 776, letter, size=25, bold=True, align="center")
        text(centre, 764, f"COD. {invoice.invoice_type:02}", size=7, bold=True, align="center")
        renderPDF.draw(logo, pdf, 28, 744)
        paragraph(94, 786, issuer["name"], 174, bold=True)
        text(28, 735, "Domicilio comercial:", bold=True)
        paragraph(28, 729, issuer.get("address") or "No informado", 253)
        paragraph(28, 700, "Condición frente al IVA: " + issuer.get("vat", "No informada"), 253, bold=True)
        text(330, 779, "FACTURA", size=19, bold=True)
        text(330, 757, f"Punto de venta: {invoice.point_of_sale:05}    Comp. Nro: {invoice.number:08}", size=8.5, bold=True)
        text(330, 741, f"Fecha de emisión: {formatted_date(invoice.issue_date)}", bold=True)
        text(330, 721, f"CUIT: {issuer['cuit']}")
        text(330, 706, f"Ingresos Brutos: {issuer.get('iibb') or 'No informado'}")
        text(330, 691, f"Inicio de actividades: {formatted_date(issuer.get('start_date'))}")
        pdf.rect(margin, 650, width, 30)
        text(27, 662, f"Período facturado desde: {formatted_date(invoice.service_from)}", size=8)
        text(230, 662, f"Hasta: {formatted_date(invoice.service_to)}", size=8)
        text(360, 662, f"Vto. para el pago: {formatted_date(invoice.due_date)}", size=8)
        pdf.rect(margin, 576, width, 74)
        document_label = {80: "CUIT", 96: "DNI", 99: "Sin identificar"}.get(customer["document_type"], "Documento")
        text(27, 634, f"{document_label}: {customer['document_number']}", size=8)
        paragraph(190, 641, "Razón social: " + customer["name"], width - 182, bold=True, max_height=23)
        paragraph(27, 613, "Condición frente al IVA: " + VAT_CONDITIONS.get(customer["vat_condition"], str(customer["vat_condition"])), 253)
        paragraph(300, 613, "Domicilio: " + customer["address"], width - 292)
        paragraph(27, 594, "Condición de venta: " + (invoice.payment_terms or issuer.get("payment_terms") or "No informada"), width - 14, max_height=16)

        base = Decimal(detail["ImpOpEx"]) + Decimal(detail["ImpNeto"])
        quantity = invoice.hours if invoice.hours is not None else Decimal("1")
        unit_price = invoice.hourly_rate if invoice.hourly_rate is not None else base
        cell_style = ParagraphStyle("cell", fontName="Helvetica", fontSize=7.5, leading=10)
        header_style = ParagraphStyle("header", parent=cell_style, fontName="Helvetica-Bold")
        headers = ["Cód.", "Producto / Servicio", "Cant.", "U. medida", "Precio unit.", "% Bonif.", "Subtotal", "IVA", "Subtotal c/IVA"]
        description = [escape(invoice.concept)]
        if invoice.service_location:
            description.append("Lugar: " + escape(invoice.service_location))
        if invoice.contract_reference:
            description.append("Referencia: " + escape(invoice.contract_reference))
        row = ["", Paragraph("<br/>".join(description), cell_style), amount(quantity), "horas" if invoice.hours is not None else "servicio",
               amount(unit_price), "0,00", amount(base), "Exento" if exempt else "21%", amount(detail["ImpTotal"])]
        widths = [28, 160, 35, 36, 57, 34, 65, 39, width - 454]
        items = Table([[Paragraph(h, header_style) for h in headers], row], colWidths=widths)
        items.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dedede")),
            ("GRID", (0, 0), (-1, 0), 0.4, colors.grey), ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 1), (-1, -1), 7.5), ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ALIGN", (2, 1), (-1, -1), "RIGHT"), ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4), ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
        _, item_height = items.wrap(width, 250)
        items.drawOn(pdf, margin, 550 - item_height)

        pdf.rect(margin, 160, width, 140)
        text(30, 282, "Importes expresados en pesos argentinos.", size=8)
        text(30, 267, "Operación exenta de IVA." if exempt else "Operación gravada con IVA 21%.", size=8)
        totals = [("Importe exento", detail["ImpOpEx"]), ("Neto gravado", detail["ImpNeto"]),
                  ("IVA 21%", detail["ImpIVA"]), ("Otros tributos", detail["ImpTrib"])]
        for index, (label, value) in enumerate(totals):
            y = 278 - 21 * index
            text(478, y, label + ": $", bold=True, align="right")
            text(page_width - 27, y, amount(value), bold=True, align="right")
        pdf.line(330, 197, page_width - 27, 197)
        text(478, 178, "Importe total: $", size=11, bold=True, align="right")
        text(page_width - 27, 178, amount(detail["ImpTotal"]), size=11, bold=True, align="right")
        pdf.drawImage(ImageReader(qr_buffer), 24, 57, width=80, height=80, mask="auto")
        text(centre, 141, "Pág. 1/1", size=8, bold=True, align="center")
        text(112, 119, "Autorización de prueba - ARCA", size=10, bold=True)
        text(112, 102, f"CAE N°: {invoice.cae}", size=9, bold=True)
        text(112, 87, f"Fecha de vencimiento del CAE: {formatted_date(invoice.cae_expiry)}", size=9)
        text(centre, 31, "HOMOLOGACIÓN - SIN VALIDEZ FISCAL", size=10, bold=True, align="center")
        text(centre, 18, "Documento de prueba. No acredita una operación fiscal de producción.", size=7, align="center")
        pdf.showPage()
    pdf.save()
    return output.getvalue()
