"""Run locally once to authorize the Docker backend to access the chosen Drive."""
import argparse
import os
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("El archivo de autorización ya existe; no se sobrescribe automáticamente.")
    from google_auth_oauthlib.flow import InstalledAppFlow
    # Existing folders selected outside this OAuth app require Drive scope; this MVP
    # has no Google Picker integration for the narrower per-file consent flow.
    flow = InstalledAppFlow.from_client_secrets_file(str(args.client), scopes=["https://www.googleapis.com/auth/drive"])
    credentials = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    if not credentials.refresh_token:
        raise RuntimeError("Google no entregó un refresh token. No se guardó una autorización incompleta.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as file:
        file.write(credentials.to_json())
    print("Autorización guardada localmente. No compartas su contenido ni la agregues al repositorio.")


if __name__ == "__main__":
    main()
