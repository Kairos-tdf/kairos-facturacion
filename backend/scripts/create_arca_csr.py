"""Generate local WSASS credentials without contacting ARCA or replacing keys."""
import argparse
import os
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cuit", required=True, help="CUIT personal del usuario de WSASS, sin guiones")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if len(args.cuit) != 11 or not args.cuit.isascii() or not args.cuit.isdigit():
        parser.error("El CUIT debe contener exactamente 11 dígitos.")
    weights = (5, 4, 3, 2, 7, 6, 5, 4, 3, 2)
    check = (11 - sum(int(digit) * weight for digit, weight in zip(args.cuit[:10], weights)) % 11) % 11
    if check == 10 or check != int(args.cuit[-1]):
        parser.error("El dígito verificador del CUIT es inválido.")
    args.output.mkdir(parents=True, exist_ok=True)
    key_path, csr_path = args.output / "arca.key", args.output / "arca.csr"
    if key_path.exists() or csr_path.exists():
        parser.error("Ya existe arca.key o arca.csr. Se detiene para no reemplazar credenciales.")
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "AR"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Kairos"),
        x509.NameAttribute(NameOID.COMMON_NAME, "kairos-homologacion"),
        x509.NameAttribute(NameOID.SERIAL_NUMBER, f"CUIT {args.cuit}"),
    ])
    csr = x509.CertificateSigningRequestBuilder().subject_name(subject).sign(private_key, hashes.SHA256())
    if not csr.is_signature_valid:
        raise RuntimeError("La firma del CSR no pasó la validación local.")
    for path, contents in [
        (key_path, private_key.private_bytes(serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8, serialization.NoEncryption())),
        (csr_path, csr.public_bytes(serialization.Encoding.PEM)),
    ]:
        # Exclusive creation protects existing keys even if another process races us.
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as file:
            file.write(contents)
    print("Clave y CSR generados; firma del CSR verificada. Sólo arca.csr se presenta a WSASS.")


if __name__ == "__main__":
    main()
