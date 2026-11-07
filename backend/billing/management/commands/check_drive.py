"""Test the backend's own OAuth access without using the ChatGPT connector."""
import hashlib
import io
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from reportlab.pdfgen import canvas

from billing.drive import DriveClient


class Command(BaseCommand):
    help = "Comprueba Drive. --upload-test carga un PDF técnico, lo verifica y lo envía a la papelera. No llama a ARCA."

    def add_arguments(self, parser):
        parser.add_argument("--upload-test", action="store_true")

    def handle(self, *args, **options):
        if not settings.DRIVE_FOLDER_ID:
            raise CommandError("Configurar DRIVE_FOLDER_ID.")
        client = DriveClient.from_environment()
        folder = client.session.get(f"{client.base}/files/{settings.DRIVE_FOLDER_ID}",
            params={"fields": "id,name,mimeType,capabilities(canAddChildren)", "supportsAllDrives": "true"}, timeout=30)
        if not folder.ok or folder.json().get("mimeType") != "application/vnd.google-apps.folder":
            raise CommandError("No se pudo acceder a la carpeta de Drive.")
        if not folder.json().get("capabilities", {}).get("canAddChildren"):
            raise CommandError("La cuenta no puede agregar archivos a la carpeta.")
        self.stdout.write(f"OAuth y carpeta OK: {folder.json()['name']}")
        if not options["upload_test"]:
            return
        # This local journal keeps the same reserved ID if a previous test was interrupted.
        path = Path(settings.MEDIA_ROOT) / "drive-connection-test.json"
        record = json.loads(path.read_text()) if path.is_file() else {}
        if record and record.get("folder_id") != settings.DRIVE_FOLDER_ID:
            raise CommandError("El diario corresponde a otra carpeta. No se modifica automáticamente.")
        if not record or record.get("finished"):
            record = {"file_id": client.reserve_file_id(), "folder_id": settings.DRIVE_FOLDER_ID, "finished": False}
            path.write_text(json.dumps(record), encoding="utf-8")
        file_id = record["file_id"]
        key = "kairos-drive-connection-test"
        buffer = io.BytesIO()
        pdf = canvas.Canvas(buffer, invariant=1)
        pdf.drawString(50, 780, "KAIROS - PRUEBA TECNICA DE CONEXION A DRIVE")
        pdf.drawString(50, 755, "No es una factura. No se envio ninguna solicitud a ARCA.")
        pdf.save()
        content = buffer.getvalue()
        remote = client.get_file(file_id)
        if remote is None:
            client.upload_pdf(file_id, settings.DRIVE_FOLDER_ID, "PRUEBA TECNICA DRIVE - NO ES FACTURA.pdf", content, key)
            remote = client.get_file(file_id)
        if (not remote or remote.get("id") != file_id
            or settings.DRIVE_FOLDER_ID not in remote.get("parents", [])
            or remote.get("appProperties", {}).get("kairos_archive_key") != key):
            raise CommandError("El archivo recuperado no coincide con la prueba; no se modifica.")
        if remote.get("md5Checksum") != hashlib.md5(content).hexdigest() or int(remote.get("size", -1)) != len(content):
            raise CommandError("El contenido recuperado no coincide con el PDF de diagnóstico.")
        if not remote.get("trashed"):
            response = client.session.patch(f"{client.base}/files/{file_id}", params={"supportsAllDrives": "true", "fields": "id,trashed"}, json={"trashed": True}, timeout=30)
            if not response.ok:
                raise CommandError("Carga verificada, pero no se pudo enviar el archivo técnico a la papelera.")
        confirmed = client.get_file(file_id)
        if not confirmed or not confirmed.get("trashed"):
            raise CommandError("No se confirmó el envío a la papelera del diagnóstico.")
        record["finished"] = True
        path.write_text(json.dumps(record), encoding="utf-8")
        self.stdout.write(self.style.SUCCESS("Carga desde Docker, contenido y limpieza: OK. No se llamó a ARCA."))
