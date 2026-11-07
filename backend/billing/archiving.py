"""Reserve the Drive ID before uploading; recover without duplicating files."""
from django.conf import settings
from django.db import transaction

from .documents import invoice_filename
from .drive import DriveClient, DriveNotConfigured
from .models import Invoice, InvoiceArchive
from .pdf import invoice_pdf


def archive_invoice(invoice_id, client=None):
    invoice = Invoice.objects.get(pk=invoice_id)
    if invoice.status != "authorized" or not settings.DRIVE_FOLDER_ID:
        return
    archive, _ = InvoiceArchive.objects.get_or_create(invoice=invoice, defaults={
        "folder_id": settings.DRIVE_FOLDER_ID, "filename": invoice_filename(invoice)})
    if archive.status == "uploaded":
        return
    try:
        client = client or DriveClient.from_environment()
        # First commit: a reserved ID survives a crash during the upload.
        with transaction.atomic():
            archive = InvoiceArchive.objects.select_for_update().get(pk=archive.pk)
            if archive.status == "uploaded":
                return
            if not archive.drive_file_id:
                archive.drive_file_id = client.reserve_file_id()
                archive.save(update_fields=["drive_file_id", "updated_at"])
        with transaction.atomic():
            archive = InvoiceArchive.objects.select_for_update().get(pk=archive.pk)
            if archive.status == "uploaded":
                return
            archive.attempts += 1
            archive_key = f"{invoice.issuer_snapshot['cuit']}:{invoice.invoice_type}:{invoice.point_of_sale}:{invoice.number}"
            try:
                remote = client.get_file(archive.drive_file_id)
                if remote is None:
                    remote = client.upload_pdf(archive.drive_file_id, archive.folder_id, archive.filename, invoice_pdf(invoice), archive_key)
                if (remote.get("id") != archive.drive_file_id or remote.get("trashed")
                    or archive.folder_id not in remote.get("parents", [])
                    or remote.get("appProperties", {}).get("kairos_archive_key") != archive_key):
                    raise ValueError("El archivo existente no coincide con la factura o carpeta esperada.")
                archive.drive_url = remote.get("webViewLink") or f"https://drive.google.com/file/d/{archive.drive_file_id}/view"
                archive.status, archive.last_error = "uploaded", ""
            except Exception:
                archive.status = "error"
                archive.last_error = "Archivo no confirmado. Reintentar consultará el ID reservado; no se reemitirá la factura."
            archive.save()
    except DriveNotConfigured as error:
        InvoiceArchive.objects.filter(pk=archive.pk).exclude(status="uploaded").update(status="not_configured", last_error=str(error))
    except Exception:
        InvoiceArchive.objects.filter(pk=archive.pk).exclude(status="uploaded").update(status="error", last_error="No se pudo conectar a Drive. Revisar autorización y permisos.")
