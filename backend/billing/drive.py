"""Google Drive PDF storage. This module never calls ARCA."""
import json
import uuid
from pathlib import Path

from django.conf import settings


class DriveError(Exception):
    pass


class DriveNotConfigured(DriveError):
    pass


class DriveClient:
    base = "https://www.googleapis.com/drive/v3"

    def __init__(self, session):
        self.session = session

    @classmethod
    def from_environment(cls):
        path = Path(settings.DRIVE_CREDENTIALS_FILE)
        if not path.is_file():
            raise DriveNotConfigured("Falta autorización OAuth de Drive. Ver docs/DRIVE.md.")
        from google.auth.transport.requests import AuthorizedSession
        from google.oauth2.credentials import Credentials
        credentials = Credentials.from_authorized_user_file(str(path), scopes=["https://www.googleapis.com/auth/drive"])
        return cls(AuthorizedSession(credentials))

    def get_file(self, file_id):
        response = self.session.get(f"{self.base}/files/{file_id}", params={"fields": "id,name,parents,appProperties,webViewLink,trashed,size,md5Checksum", "supportsAllDrives": "true"}, timeout=30)
        if response.status_code == 404:
            return None
        if not response.ok:
            raise DriveError("No se pudo consultar el archivo en Drive.")
        return response.json()

    def reserve_file_id(self):
        response = self.session.get(f"{self.base}/files/generateIds", params={"count": 1, "space": "drive", "type": "files"}, timeout=30)
        if not response.ok:
            raise DriveError("No se pudo reservar un identificador en Drive.")
        return response.json()["ids"][0]

    def upload_pdf(self, file_id, folder_id, filename, content, archive_key):
        folder = self.session.get(f"{self.base}/files/{folder_id}", params={"fields": "id,mimeType,capabilities(canAddChildren)", "supportsAllDrives": "true"}, timeout=30)
        if not folder.ok or folder.json().get("mimeType") != "application/vnd.google-apps.folder" or not folder.json().get("capabilities", {}).get("canAddChildren"):
            raise DriveError("La carpeta de Drive no está disponible o no permite agregar archivos.")
        boundary = "kairos_" + uuid.uuid4().hex
        metadata = {"id": file_id, "name": filename, "parents": [folder_id], "mimeType": "application/pdf",
                    "appProperties": {"kairos_archive_key": archive_key}}
        body = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode()
                + json.dumps(metadata).encode() + f"\r\n--{boundary}\r\nContent-Type: application/pdf\r\n\r\n".encode()
                + content + f"\r\n--{boundary}--\r\n".encode())
        response = self.session.post("https://www.googleapis.com/upload/drive/v3/files",
            params={"uploadType": "multipart", "supportsAllDrives": "true", "fields": "id,name,parents,appProperties,webViewLink,trashed"},
            headers={"Content-Type": f"multipart/related; boundary={boundary}"}, data=body, timeout=60)
        if not response.ok:
            # In particular, a conflict/timeout must be reconciled by GET on the same reserved ID.
            raise DriveError("No se confirmó la carga. Se consultará el mismo ID antes de reintentar.")
        return response.json()
