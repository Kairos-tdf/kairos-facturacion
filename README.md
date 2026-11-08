# Kairos · MVP de facturación

Servicio independiente para registrar clientes, programar y autorizar facturas de servicios ante ARCA, consultar resultados y descargar PDF. Stack: Django REST Framework, PostgreSQL, Vue, Nginx, Celery, RabbitMQ y Docker Compose.

**Esta entrega usa exclusivamente homologación. No está habilitada para producción.** Cubre A/B en ARS con un concepto, exento de IVA por defecto y opción de agregar IVA 21%. Incluye archivo en Drive, envío SMTP del PDF, lotes y recurrencias mensuales. La integración con RR. HH. queda para una etapa posterior.

En esta instalación local la autorización de Drive ya fue completada y se comprobó una carga técnica desde Docker. Las nuevas instalaciones deben seguir `docs/DRIVE.md`.

El correo de esta instalación está habilitado en modo de prueba: todos los nuevos envíos se redirigen a `eliaslipovetzky23@gmail.com`. El primer correo con PDF fue aceptado por Gmail desde `kairos.tdf.admi@gmail.com`. Ver `docs/CORREO.md` para configuración, estados y límites de reintento.

## Documentos

- [Campos de una factura de limpieza](docs/FACTURACION-LIMPIEZA.md): abono, horas, datos del servicio y ejemplos CSV.

- [Interfaz y flujos](docs/INTERFAZ-Y-FLUJOS.md): pantallas, calendario, CSV, login, registro y plantillas de correo.

- [Revisión contable previa a producción](docs/REVISION-CONTABLE.md): criterios y casos para obtener la conformidad del contador.

- [Requerimientos y alcance para Kairos](docs/REQUERIMIENTOS-KAIROS.md).
- [Acceso al sandbox y pruebas reales de ARCA](docs/HOMOLOGACION.md).
- [Pruebas realizadas y limitaciones de esta sesión](docs/VALIDACION.md).
- [Carpeta de Drive y autorización del archivo automático](docs/DRIVE.md).
- [Configuración y funcionamiento del correo](docs/CORREO.md).

## Ejecutar con Docker

Requisitos: Docker Engine/Desktop con Compose y permiso para usar el motor, conexión para descargar imágenes y dependencias. Ejecutar desde esta carpeta en PowerShell.

```powershell
Copy-Item .env.example .env
```

Editar `.env`: cambiar todas las contraseñas y la clave Django. Para emitir, completar credenciales y datos fiscales según `docs/HOMOLOGACION.md`. Se puede iniciar la interfaz y registrar clientes sin credenciales ARCA. Para crear una programación hace falta el CUIT del emisor; sin certificado o clave la emisión quedará pendiente con un mensaje de configuración.

```powershell
docker compose up -d db rabbitmq
docker compose build
docker compose run --rm backend python manage.py migrate
docker compose run --rm backend python manage.py createsuperuser
docker compose up -d
```

Abrir **http://localhost:8080** e iniciar sesión con el usuario creado. Las credenciales no se guardan en el frontend. La API utiliza sesión y CSRF. El servicio se publica sólo en la interfaz local. No ejecutar varias instancias de Beat. No compartir el punto de venta de este piloto con otro emisor: la aplicación coordina sus propios workers, no aplicaciones externas.

Si el puerto está ocupado, cambiar `KAIROS_WEB_PORT` en `.env` y ajustar `DJANGO_CSRF_TRUSTED_ORIGINS` al mismo puerto. En la instalación local validada se usó **http://localhost:8081**, porque 8080 ya estaba en uso. Se generó `.env` con contraseñas aleatorias. El 7 de noviembre se configuró y verificó el acceso de homologación: autenticación y consulta exitosas, sin emitir comprobantes. Ver `docs/VALIDACION.md`.

Las programaciones viven en PostgreSQL; Beat las despacha cada minuto. Si RabbitMQ cae, el siguiente ciclo puede recuperarlas. Si un worker se interrumpe luego de enviar, la solicitud y el número ya están guardados para consultar antes de reemitir. Se detiene toda la serie tipo/punto de venta si hay una reserva sin resolver.

## Uso del piloto

1. Registrar un cliente desde la pantalla o importar `examples/clientes.csv` adaptado con datos de prueba válidos. CSV UTF-8, separador coma, encabezados exactos, documentos como texto y `active` como `true`/`false`. La importación crea clientes nuevos: no actualiza los existentes.
2. Elegir cliente y tipo A/B, ingresar concepto, período, **importe del servicio sin IVA** y fechas. El tratamiento predeterminado es **Exento**: el total coincide con el importe ingresado. Si se selecciona **Agregar IVA 21%**, el impuesto se suma con cálculo decimal y redondeo a dos decimales.
3. Programar fecha y hora. La fecha de emisión debe coincidir con el día programado en Argentina.
4. Actualizar el listado después del siguiente ciclo; verificar estado y descargar PDF si fue autorizado.
5. Frente a un resultado incierto, pedir reintento. Frente a rechazo o bloqueo, revisar antes de continuar: este MVP no incluye editor de correcciones fiscales.

Todos los usuarios autenticados del piloto tienen los mismos permisos operativos. El administrador puede consultar facturas en `/admin/`, pero no modificarlas ni eliminarlas. Los registros emitidos conservan copias de los datos del cliente y emisor.

### IVA opcional

La API acepta `vat_treatment: "exempt"` (predeterminado si se omite) o `vat_treatment: "vat_21"`. `net_amount` conserva su nombre por compatibilidad: representa el importe del servicio antes de agregar impuestos; en una operación exenta representa el importe exento. La respuesta incluye `vat_amount` y `total_amount`, de sólo lectura.

| Tratamiento | Importe del servicio | IVA | Total |
|---|---:|---:|---:|
| Exento | 100.00 | 0.00 | 100.00 |
| Agregar IVA 21% | 100.00 | 21.00 | 121.00 |

Para ARCA, una operación exenta informa su importe en `ImpOpEx`, con `ImpNeto=0` e `ImpIVA=0`, sin array `Iva`. No se utiliza una alícuota del 0%. La condición frente al IVA del cliente se conserva separada y no se modifica al elegir la exención del servicio.

La migración conserva el 21% para todas las facturas preexistentes, incluidas pendientes e inciertas. El nuevo valor predeterminado sólo aplica a altas nuevas. Las solicitudes reservadas y los PDF se basan en los datos fiscales congelados. Para actualizar una instalación existente: compilar, ejecutar `python manage.py migrate` mediante Compose y recrear los servicios.

## Pruebas

Pruebas offline de reglas y contrato SOAP, sin instalar dependencias ni conectar ARCA:

```powershell
Set-Location backend
python -m unittest discover -s tests -p 'test_*.py' -v
```

Desde la raíz, ejecutar la suite Django contra un PostgreSQL de pruebas creado por Django. No usar una base de producción. El usuario DB del Compose tiene permiso para crear esta base:

```powershell
docker compose run --rm backend python manage.py test billing -v 2
docker compose run --rm backend python manage.py makemigrations --check --dry-run
docker compose run --rm backend python manage.py check
```

Esta suite cubre duplicados, recuperación de timeout, número ocupado, acceso y atomicidad CSV. Las pruebas offline no prueban disponibilidad de ARCA, credenciales, WSDL vigente ni reglas fiscales reales. Para autenticación, consulta y emisión reales, seguir `docs/HOMOLOGACION.md`.

## API y estructura

| Ruta | Operación |
|---|---|
| `/api/clients/` | GET paginado, POST alta |
| `/api/clients/{id}/` | GET, PUT actualización completa |
| `/api/clients/import-csv/` | POST multipart, campo `file` |
| `/api/invoices/` | GET paginado, POST programación |
| `/api/invoices/{id}/` | GET estado y solicitud fiscal |
| `/api/invoices/{id}/retry/` | POST reintento seguro |
| `/api/invoices/{id}/pdf/` | GET PDF autorizado |
| `/api/invoices/{id}/archive/` | POST archivo/reintento en Drive, independiente de la emisión |
| `/api/invoices/{id}/email/` | POST primera entrega por correo, independiente de ARCA y Drive |

`billing/domain.py` contiene reglas puras; `arca.py`, autenticación y llamadas SOAP; `services.py`, coordinación transaccional; `tasks.py`, tareas; `serializers.py`, validaciones; `views.py`, API; `pdf.py`, documento. `frontend/src/App.vue` es la interfaz del piloto.

`documents.py` define el nombre cliente/mes/código; `drive.py` es el cliente REST de Google; `archiving.py` guarda el ID reservado y coordina los reintentos. El PDF usa el SVG de Kairos tomado del proyecto Manejo de horas, adaptado a negro y conservado en `billing/assets`. Incluye original, duplicado y triplicado con la misma información fiscal.

Las futuras integraciones pueden completar `source`, `external_id`, `hours` y `hourly_rate` al crear una factura por API. Si se informan horas y tarifa deben coincidir con el neto redondeado. El sistema no obtiene ni aprueba horas de RR. HH. por sí mismo.

### Prueba de emisión en homologación

El 7 de noviembre se autorizó y consultó una factura B exenta de ARS 100.00, `00001-00000001`, para Cliente de Prueba Kairos. El PDF está en `artifacts/homologacion/factura-B-00001-00000001.pdf` y en el volumen `media`. No se enviaron correos.

El comando reproducible requiere habilitación explícita:

```powershell
docker compose run --rm backend python manage.py test_arca_emission --emit --email CORREO_DE_PRUEBA
```

Este comando solicita una emisión en homologación; no forma parte de los tests automáticos. Comprueba los hosts de WSAA, WSFE y del binding SOAP, crea un usuario técnico sin acceso por contraseña, conserva un identificador externo fijo, procesa la factura y contrasta la consulta independiente antes de generar el PDF. No configura email saliente. La repetición online no se ejecutó: la revisión automática la rechazó por el riesgo de duplicados; la prevención de duplicados se prueba con respuestas simuladas.

El cliente de esta prueba usa consumidor final sin identificar (`document_type=99`, `document_number="0"`, `vat_condition=5`), sin inventar un documento personal. El formulario completa número y condición al elegir esa modalidad. La aceptación comprobada corresponde al importe pequeño de esta prueba; para otros importes o escenarios se deben validar las reglas de identificación de ARCA.

## Configuración y operación

`.env.example` enumera las variables. Los archivos de claves están excluidos del control de versiones y se montan sólo para lectura. El caché de tickets WSAA vive en el volumen `media`, con permisos de archivo restringidos. Nunca publicar sus archivos.

Los volúmenes `postgres`, `rabbitmq` y `media` sobreviven a la recreación de contenedores. No ejecutar `docker compose down -v` si se quieren conservar. Para detener sin borrar datos: `docker compose down`. El perfil ops incluye backups diarios y verificación de restauración aislada; ver docs/OPERACION.md.

Para revisar actividad: `docker compose logs --tail=100 backend worker beat`. No habilitar logging SOAP completo: puede exponer tokens y datos personales.

La instalación declara rangos acotados de dependencias. Se verificó la descarga y compilación dentro de Docker después de habilitar los permisos. Antes de producción generar locks, revisar dependencias y fijar imágenes. El frontend instala dependencias durante el build.


Ver [guía de operación](docs/OPERACION.md) para lotes, recurrencia, permisos, avisos y preparación de producción.
