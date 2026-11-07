# Operación del piloto Kairos

La interfaz ahora dispone de pantallas independientes, calendario, CSV con vista previa, login/registro y plantillas de correo. Ver [Interfaz y flujos](INTERFAZ-Y-FLUJOS.md).

## Datos obligatorios y avisos

Si faltan datos del emisor o del cliente, no se emite ni se envía. Se validan razón social, identificación, domicilio, condición fiscal, correo y datos fiscales del emisor. La fecha de inicio debe ser válida. Los importes variables requieren aprobación para el período correspondiente: nunca se reemplazan por cero ni por el importe de otro mes.

El panel muestra los avisos pendientes. Son avisos dentro de la aplicación; no se ha implementado un correo de alerta al administrador. Las tareas ya programadas también vuelven a validar sus datos congelados antes de llamar a ARCA o SMTP. Corregir un cliente no modifica un comprobante autorizado.

## Lotes y recurrencia

Seleccionar clientes e importes, completar concepto, período y fechas, crear el borrador y revisar la vista previa. Aprobar genera todas las facturas del lote en una transacción. Repetir la aprobación no duplica sus miembros.

Las reglas mensuales se crean pausadas. Admiten importe fijo o variable aprobado por período, día y hora, período actual/anterior y plazo de pago. Si falta un importe variable, queda un aviso y no se crea la factura. Si pasó el día previsto, se pausa la regla para revisión y reprogramación. Los días que no existen en un mes se ajustan al último día.

## Revisión administrativa

Se puede corregir y reprogramar un intento pendiente, rechazado o bloqueado sin CAE. Si hay un número reservado, se consulta primero ARCA. Un comprobante autorizado conserva sus datos y no se cancela desde estas acciones; las notas de crédito no están implementadas.

La conciliación consulta ARCA sin solicitar otra autorización. Las correcciones, cancelaciones y decisiones sobre correos requieren motivo y quedan en el historial. Ante un correo incierto, revisar Enviados antes de confirmar si salió o autorizar un nuevo intento.

## Acceso

Usuario local: `kairos-admin`. La contraseña está en `secrets/admin-password.txt`; no se muestra en logs. Cambiarla desde Django Admin. Roles: Consulta, Operación y Administración. El API verifica los permisos aunque se invoque fuera de la interfaz.

## Copias de seguridad

El servicio `backup`, perfil `ops`, guarda un dump PostgreSQL diario en `backups/`. Debe permanecer funcionando Docker. No borra copias automáticamente. Esta carpeta contiene datos personales: protegerla y copiarla además a un destino independiente del equipo. Los secretos y el volumen `media` requieren su propia copia protegida.

```powershell
docker compose --profile ops up -d backup
docker compose --profile ops run --rm backup sh /ops/backup.sh --once
powershell -NoProfile -ExecutionPolicy Bypass -File ops/verify-restore.ps1
```

La verificación restaura en una base temporal con UUID y elimina únicamente esa base al terminar. Nunca restaura sobre la base principal. `backups/last-success.txt` y `restore-check-last.txt` registran las últimas comprobaciones.

## Preparación de producción

La integración permanece bloqueada en homologación. No se han habilitado facturas fiscales reales ni correos a clientes: los envíos siguen redirigidos a `eliaslipovetzky23@gmail.com` y existe además un bloqueo en código para destinatarios reales.

`compose.production.yaml`, `ops/nginx.production.conf` y `.env.production.example` son plantillas, no un despliegue activado. Faltan dominio, certificado TLS, credenciales ARCA de producción, autorización WSFE y punto de venta de producción, revisión de datos fiscales y revisión explícita del adaptador antes de cambiar sus endpoints. La plantilla tampoco monta todavía los certificados ARCA de producción: completar y revisar ese montaje junto con la activación. No reutilizar las claves de homologación como credenciales de producción.

```powershell
docker compose run --rm backend python manage.py production_readiness --json
```

Este informe no conecta con producción. La habilitación de correos reales queda expresamente fuera del trabajo autorizado.
