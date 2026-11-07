"""Homologation-only SOAP adapter. Dependencies are loaded only on real use."""
import base64
import hashlib
import json
import os
import threading
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

WSAA = "https://wsaahomo.afip.gov.ar/ws/services/LoginCms?WSDL"
WSFE = "https://wswhomo.afip.gov.ar/wsfev1/service.asmx?WSDL"
_ticket_lock = threading.Lock()
_tickets = {}


class ArcaError(Exception):
    pass


class Rejected(ArcaError):
    pass


def soap_client(url):
    from requests import Session
    from zeep import Client, Settings
    from zeep.transports import Transport
    session = Session()
    return Client(url, transport=Transport(session=session, timeout=20, operation_timeout=45),
                  settings=Settings(strict=True, forbid_dtd=True, forbid_entities=True))


def serialize(value):
    if isinstance(value, dict):
        return value
    from zeep.helpers import serialize_object
    return serialize_object(value, target_cls=dict)


def _request_credentials(certificate, private_key):
    """Cache the ticket in process memory; never log tokens or signed CMS."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.serialization import pkcs7
    key_id = (certificate, private_key)
    with _ticket_lock:
        now = datetime.now(timezone.utc)
        cached = _tickets.get(key_id)
        if cached and cached[0] > now + timedelta(minutes=5):
            return cached[1]
        cert = x509.load_pem_x509_certificate(Path(certificate).read_bytes())
        key = serialization.load_pem_private_key(Path(private_key).read_bytes(), password=None)
        request = ET.Element("loginTicketRequest", version="1.0")
        header = ET.SubElement(request, "header")
        for name, value in {"uniqueId": str(int(now.timestamp())),
                            "generationTime": (now - timedelta(minutes=5)).isoformat(),
                            "expirationTime": (now + timedelta(hours=1)).isoformat()}.items():
            ET.SubElement(header, name).text = value
        ET.SubElement(request, "service").text = "wsfe"
        cms = (pkcs7.PKCS7SignatureBuilder().set_data(ET.tostring(request))
               .add_signer(cert, key, hashes.SHA256()).sign(serialization.Encoding.DER, [pkcs7.PKCS7Options.Binary]))
        response = soap_client(WSAA).service.loginCms(base64.b64encode(cms).decode())
        root = ET.fromstring(response)
        auth = {"Token": root.findtext("credentials/token"), "Sign": root.findtext("credentials/sign")}
        if not all(auth.values()):
            raise ArcaError("WSAA no devolvió credenciales completas.")
        expires = datetime.fromisoformat(root.findtext("header/expirationTime").replace("Z", "+00:00"))
        _tickets[key_id] = (expires, auth)
        return auth


def credentials(certificate, private_key):
    """Linux/Docker shared ticket cache, locked across worker and CLI processes."""
    import fcntl
    cache_dir = Path(os.getenv("ARCA_TICKET_DIR", "/app/media/wsaa"))
    cache_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    fingerprint = hashlib.sha256(Path(certificate).read_bytes()).hexdigest()
    path = cache_dir / f"{fingerprint}.json"
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    with os.fdopen(fd, "r+", encoding="utf-8") as cache:
        fcntl.flock(cache.fileno(), fcntl.LOCK_EX)
        try:
            data = json.load(cache)
            expiry = datetime.fromisoformat(data["expires"])
            if expiry > datetime.now(timezone.utc) + timedelta(minutes=5):
                return {"Token": data["Token"], "Sign": data["Sign"]}
        except (ValueError, KeyError, TypeError):
            pass
        auth = _request_credentials(certificate, private_key)
        expiry = _tickets[(certificate, private_key)][0]
        cache.seek(0)
        cache.truncate()
        json.dump({**auth, "expires": expiry.isoformat()}, cache)
        cache.flush()
        os.fsync(cache.fileno())
        return auth


class ArcaClient:
    def __init__(self, service, auth):
        self.service, self.auth = service, auth

    @classmethod
    def from_environment(cls):
        cuit = os.getenv("ARCA_CUIT", "")
        cert, key = os.getenv("ARCA_CERT", ""), os.getenv("ARCA_KEY", "")
        if not (len(cuit) == 11 and cuit.isdigit() and Path(cert).is_file() and Path(key).is_file()):
            raise ArcaError("Faltan CUIT y/o certificado y clave de homologación. Ver docs/HOMOLOGACION.md.")
        return cls(soap_client(WSFE).service, {**credentials(cert, key), "Cuit": int(cuit)})

    def last_number(self, point, kind):
        result = serialize(self.service.FECompUltimoAutorizado(Auth=self.auth, PtoVta=point, CbteTipo=kind))
        if result.get("Errors"):
            raise ArcaError("ARCA rechazó la consulta del último comprobante.")
        return int(result["CbteNro"])

    def consult(self, point, kind, number):
        response = serialize(self.service.FECompConsultar(Auth=self.auth, FeCompConsReq={
            "PtoVta": point, "CbteTipo": kind, "CbteNro": number}))
        if response.get("ResultGet"):
            return response["ResultGet"]
        errors = (response.get("Errors") or {}).get("Err", [])
        # 602: no existen datos. Other errors do not prove absence.
        if errors and all(int(e["Code"]) == 602 for e in errors):
            return None
        raise ArcaError("No se pudo determinar si el comprobante existe en ARCA.")

    def authorize(self, point, kind, detail):
        response = serialize(self.service.FECAESolicitar(Auth=self.auth, FeCAEReq={
            "FeCabReq": {"CantReg": 1, "PtoVta": point, "CbteTipo": kind},
            "FeDetReq": {"FECAEDetRequest": [detail]}}))
        items = (response.get("FeDetResp") or {}).get("FECAEDetResponse", [])
        if items and items[0].get("Resultado") == "A" and items[0].get("CAE"):
            return items[0]
        if items and items[0].get("Resultado") == "R":
            codes = [str(int(item["Code"])) for item in (items[0].get("Observaciones") or {}).get("Obs", [])]
            raise Rejected("Comprobante rechazado por ARCA. Códigos: " + (", ".join(codes) or "sin detalle"))
        # A malformed/error response is uncertain: consult before doing anything else.
        raise ArcaError("Respuesta de autorización incierta; requiere consulta.")
