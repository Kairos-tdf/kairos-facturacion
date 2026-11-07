# Envío de facturas por correo

## Estado de la instalación

El envío SMTP de Gmail está implementado y habilitado **en modo de prueba**:

- Remitente: `kairos.tdf.admi@gmail.com`.
- Destinatario forzado de pruebas: `eliaslipovetzky23@gmail.com`.
- Contraseña de aplicación guardada en `secrets/smtp-password.txt`, montada de sólo lectura; nunca se imprime ni se incorpora al repositorio.
- El servidor SMTP aceptó el correo correspondiente a la factura interna 1, B `00001-00000001`, con su PDF adjunto. Esto no confirma lectura ni entrega en bandeja de entrada.
- El asunto y cuerpo identifican claramente HOMOLOGACIÓN, SIN VALIDEZ FISCAL y que no corresponde realizar pagos.

## Configuración

```dotenv
EMAIL_ENABLED=true
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=kairos.tdf.admi@gmail.com
EMAIL_PASSWORD_FILE=/run/secrets/smtp-password.txt
DEFAULT_FROM_EMAIL=kairos.tdf.admi@gmail.com
EMAIL_TEST_RECIPIENT=eliaslipovetzky23@gmail.com
```

Se utiliza STARTTLS con verificación de certificado. La contraseña de aplicación se lee al intentar enviar, quitando los espacios de agrupación que muestra Google. No se utiliza la contraseña principal de Gmail.

Mientras `EMAIL_TEST_RECIPIENT` tenga un valor, todos los correos nuevos se envían a esa cuenta aunque el cliente tenga otro correo. Para enviar a clientes, ese valor deberá quedar vacío y cada factura usará el email congelado en su snapshot. Las entregas ya creadas conservan su destinatario original. El backend sigue siendo exclusivamente de homologación; habilitar correo no activa facturación de producción.

## Circuito y estados

Beat detecta facturas autorizadas cada minuto y encola el correo de forma independiente de la emisión y Drive. El PDF incluye las tres copias y el nombre cliente/mes/código. No hace falta que Drive esté disponible para adjuntarlo.

La tabla `InvoiceEmail` conserva destinatario, remitente, Message-ID, intentos, estado y momento de aceptación SMTP. Estados:

- `pending`: pendiente de envío.
- `not_configured`: faltan parámetros o contraseña; no hubo envío.
- `sending`: se registró el inicio del intento antes de hablar con SMTP.
- `sent`: SMTP aceptó el mensaje. No prueba recepción ni lectura.
- `error`: se sabe que el mensaje no fue aceptado; hasta 3 intentos con espera creciente.
- `uncertain`: se perdió la confirmación o el proceso terminó durante un envío. No se reenvía automáticamente; revisar la carpeta Enviados del remitente usando el Message-ID y destinatario.

Los envíos `sending` abandonados por más de 15 minutos pasan a `uncertain`. Si falla la desconexión SMTP después de aceptar el mensaje, se mantiene `sent` y no se duplica el correo. SMTP no ofrece una garantía general de entrega exactamente una vez; se prioriza no reenviar cuando el resultado es incierto.

La interfaz muestra el estado y el error del correo, y ofrece **Enviar email** para los casos pendientes. `POST /api/invoices/{id}/email/` solicita la primera entrega; si ya está enviada, devuelve ese estado sin reenviar. El MVP no incluye todavía un flujo para autorizar un segundo envío intencional ni resolver manualmente entregas inciertas desde la pantalla.

## Prueba explícita

```powershell
docker compose run --rm backend python manage.py send_test_invoice_email --invoice 1 --send
```

Requiere correo habilitado y una casilla de pruebas configurada. Si esa factura ya fue enviada, no genera otra entrega. No llama a ARCA ni crea otro comprobante. No ejecutar reenvíos ciegos si se muestra un estado incierto.

## Validación

35 tests Django aprobados. Los casos de correo cubren PDF adjunto y CAE, destinatario forzado, doble entrega de tarea, errores conocidos con backoff, timeout incierto sin reenvío, interrupción con estado sending, límite de intentos, configuración faltante, correo deshabilitado, factura no autorizada, rechazo SMTP, fallo de autenticación y desconexión posterior a la aceptación.

## Referencia

[Contraseñas de aplicaciones de Google](https://support.google.com/accounts/answer/185833).
