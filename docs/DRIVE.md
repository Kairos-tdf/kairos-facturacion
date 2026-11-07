# Almacenamiento de facturas en Google Drive

## Destino acordado

Carpeta **PRUEBA INTEGRACION**:
[Abrir carpeta](https://drive.google.com/drive/folders/1lLQtlG4nNceO-Qq3Ym983lQMg-VUiv9e).

```dotenv
DRIVE_FOLDER_ID=1lLQtlG4nNceO-Qq3Ym983lQMg-VUiv9e
DRIVE_CREDENTIALS_FILE=/run/secrets/drive-oauth.json
```

Se archivan directamente en esta carpeta, sin modificar su organización ni sus permisos. Nombre: **CLIENTE MES LETRA-PUNTO-NÚMERO.pdf**. El cliente proviene de los datos congelados; el mes, del período del servicio. El código completo distingue comprobantes A/B y distintos puntos de venta. Ejemplo: `YEHUIN OCTUBRE A-00002-00001382.pdf`.

## Qué está implementado

- PDF A4 con logo vectorial Kairos en negro, formato inspirado en la factura de referencia y tres copias: original, duplicado y triplicado. Los datos fiscales siguen siendo los del comprobante autorizado. En esta entrega todos los PDF mantienen la marca de homologación.
- Descarga desde la API con el nombre acordado.
- Archivo en Drive con tarea independiente de la emisión, estado propio y reintentos.
- ID de archivo reservado y guardado antes de cargar. Si se interrumpe la carga, se consulta ese ID en el siguiente intento, evitando crear otro PDF por cada reintento.
- Botones **Guardar en Drive** y **Ver en Drive**, además de error de archivo visible en la interfaz.
- El archivo falla de forma independiente: nunca vuelve a emitir la factura ni cambia su CAE.

La conexión de Google Drive de ChatGPT permite subir la muestra desde esta conversación. **No proporciona automáticamente credenciales al contenedor Django.** Para almacenar futuras facturas sin intervención hay que autorizar la aplicación como se indica a continuación.

**Estado actual:** el usuario completó la autorización OAuth. El backend accedió a PRUEBA INTEGRACION, confirmó permiso de escritura y realizó una carga real de diagnóstico. Se verificaron tamaño y checksum del PDF, y se confirmó su envío a la papelera. La factura existente permaneció intacta. Los servicios quedaron actualizados y el archivado automático habilitado.

Para comprobar de nuevo sólo acceso y permisos:

```powershell
docker compose run --rm backend python manage.py check_drive
```

Prueba técnica de carga, con limpieza en la papelera (no emite facturas):

```powershell
docker compose run --rm backend python manage.py check_drive --upload-test
```

## Habilitar archivo automático desde Docker

1. En un proyecto de Google Cloud bajo control de la empresa, habilitar Google Drive API.
2. Configurar la pantalla de consentimiento OAuth y, si está en modo de prueba, agregar como usuario de prueba la cuenta que administra la carpeta.
3. Crear un cliente OAuth de tipo **Aplicación de escritorio** y descargarlo como `secrets/drive-client.json`.
4. Desde una terminal local con Python, ejecutar:

```powershell
python -m pip install google-auth-oauthlib
python backend/scripts/authorize_drive.py --client secrets/drive-client.json --output secrets/drive-oauth.json
```

El navegador abrirá la autorización de Google. Elegir la cuenta que tiene permiso para agregar archivos a la carpeta. El script guarda el refresh token localmente, no lo muestra en pantalla. No pegar tokens en el chat ni subirlos al repositorio.

Este MVP solicita el alcance `https://www.googleapis.com/auth/drive` para poder trabajar con la carpeta existente elegida por su ID. Es un permiso amplio de Drive: revisar el consentimiento antes de aceptarlo. Una futura integración con Google Picker permitiría adoptar el alcance más limitado `drive.file`.

5. Confirmar las variables de `.env`, aplicar migraciones y recrear servicios:

```powershell
docker compose run --rm backend python manage.py migrate
docker compose up -d --wait
```

Con las credenciales disponibles, Beat despacha el archivo de los comprobantes autorizados cada minuto. También se puede solicitar por `POST /api/invoices/{id}/archive/`. Las filas ya archivadas no se vuelven a subir. Los archivos existentes no se sobrescriben automáticamente si después cambia el diseño del PDF.

La carpeta compartida en Mi unidad no equivale a una unidad compartida de Google Workspace. Para esta configuración se usa OAuth de un usuario; una cuenta de servicio independiente no tiene cuota personal para ser propietaria de archivos. Si Google mantiene la aplicación externa en modo Testing, revisar la duración del refresh token antes de operar de forma permanente.

## Regenerar un PDF sin emitir otra factura

```powershell
docker compose run --rm backend python manage.py export_invoice --invoice 1
```

Este comando lee el comprobante ya autorizado y guarda el PDF en el volumen `media`, dentro de `exports`. No autentica, consulta ni emite ante ARCA.

## Fuentes

- [Crear archivos y usar identificadores pregenerados](https://developers.google.com/workspace/drive/api/guides/create-file).
- [Carpetas y restricciones de cuentas de servicio](https://developers.google.com/workspace/drive/api/guides/folder).
- [Propiedades privadas de archivos](https://developers.google.com/workspace/drive/api/guides/properties).
