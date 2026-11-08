# Registro de validación

Última actualización: 7 de noviembre de 2026.

## Ejecutado

Última suite después de incorporar correo SMTP: **35 tests Django aprobados**. Las cifras de las etapas anteriores se conservan abajo como historial.

- Suite offline con Python 3.11.7, actualizada para IVA opcional: **13 pruebas aprobadas**, **1 prueba real omitida deliberadamente** por falta de credenciales y opt-in.
- Compilación sintáctica de todos los módulos Python: correcta. Comprobación sintáctica JavaScript del script Vue, entrada y configuración Vite: correcta; no reemplaza la compilación del template Vue.
- Validación de estructura con `docker compose config --quiet`, usando los valores de `.env.example`: correcta. No requiere iniciar el motor ni los servicios.
- Tras habilitar las aprobaciones: acceso a Docker Engine 29.5.3 y descargas de imágenes, paquetes Python y npm comprobados.
- Compilación Docker de backend, worker, Beat y frontend/Nginx completada. Vue compilado mediante Vite.
- Suite Django sobre PostgreSQL real: **15 pruebas aprobadas**. Incluye duplicados, recuperación tras timeout, bloqueo por discrepancia, detención de la serie ante una reserva incierta, atomicidad CSV y denegación sin autenticación; también altas exentas por defecto, IVA 21% explícito, rechazo de tratamientos inválidos, PDF, solicitud reservada inmutable, migración de facturas anteriores, consumidor final sin identificar y bloqueo del comando de prueba sin opt-in o con URLs de producción.
- `makemigrations --check --dry-run`: sin cambios pendientes; chequeo de Django sin problemas.
- Migraciones aplicadas a la base local. Configuración `.env` creada con secretos aleatorios; después se configuró el CUIT representado de homologación autorizado por el usuario.
- Pruebas HTTP por Nginx desde la red interna: página principal 200, login 200, CSS del administrador 200 y API sin sesión 403.
- Puerto local cambiado a 8081 porque 8080 estaba ocupado. El puerto es configurable mediante `KAIROS_WEB_PORT`.
- Después del ajuste de compatibilidad: Celery respondió `pong` por RabbitMQ, con un nodo online. Se repitieron los tests Django y las comprobaciones HTTP, todos correctos.
- Migración `0002_invoice_vat_treatment` aplicada. La prueba de migración verifica que las facturas existentes, incluidas pendientes e inciertas, conservan `vat_21` y su solicitud fiscal, mientras que el valor predeterminado para nuevas facturas pasa a `exempt`.

## IVA opcional

Se verificó que una factura exenta informa `ImpOpEx`, con neto gravado e IVA en cero y sin array `Iva`; al seleccionar IVA 21% se informa neto gravado, impuesto redondeado y alícuota ARCA 5. No se modifica la condición fiscal del cliente. Referencia: [manual oficial WSFEv1](https://www.arca.gob.ar/ws/documentacion/manuales/manual-desarrollador-ARCA-COMPG.pdf).
- Casos: redondeo decimal e IVA; fechas e importes inválidos; estructura de autorización; respuesta aprobada; rechazo explícito; respuesta incierta; ausencia vs error de consulta; correspondencia de datos al reconciliar; detención previa a la red cuando faltan credenciales (algunos casos comparten un método de test).

## No ejecutado en esta sesión

- Flujo completo de una nueva factura programada con archivo automático: la carga real del backend se verificó con un PDF técnico; el circuito de cola/archivo se prueba automáticamente con respuestas simuladas.

- Emisión real de homologación con factura A o IVA 21% (los casos se verificaron offline con respuestas simuladas).
- Repetición online del comando de emisión: rechazada por la revisión automática por el riesgo de duplicados; no ejecutada. Las pruebas simuladas de duplicados continúan aprobadas.
- Prueba interactiva completa de la interfaz desde un navegador.

## Conexión real de sólo lectura — 7 de noviembre de 2026

- Certificado y clave privada: correspondencia criptográfica verificada localmente.
- `python manage.py check_arca`: exitoso; último comprobante B del punto de venta 1 = 0.
- Test `test_wsaa_and_last_authorized`, con `RUN_ARCA_SANDBOX=1`: 1 prueba aprobada contra homologación.
- URLs verificadas dentro del contenedor: WSAA `https://wsaahomo.afip.gov.ar/ws/services/LoginCms?WSDL` y WSFE `https://wswhomo.afip.gov.ar/wsfev1/service.asmx?WSDL`.
- La prueba utiliza `FECompUltimoAutorizado`, no `FECAESolicitar`. El endpoint de producción no está configurado en el adaptador.
- Base local: 0 facturas al verificar inicialmente la autenticación. Luego se creó el único comprobante de prueba indicado a continuación.

## Emisión en homologación — 7 de noviembre de 2026

- Cliente: Cliente de Prueba Kairos; consumidor final sin identificar, documento tipo 99/número 0, condición IVA 5. El correo indicado por el usuario quedó registrado como dato local, sin enviar mensajes.
- Comprobante: B `00001-00000001`, ID interno 1, concepto Servicio de prueba - homologación.
- Total ARS 100.00; importe exento ARS 100.00; neto gravado e IVA ARS 0.00.
- CAE: `86451063878932`; vencimiento del CAE: `20261117`.
- Consulta independiente: datos y CAE coinciden con la solicitud guardada.
- PDF generado con marca de homologación y copiado a `artifacts/homologacion/factura-B-00001-00000001.pdf`.
- El comando verifica los hosts de homologación antes de crear trabajo; la suite prueba que no se conecta si se omite `--emit` o se configura una URL de producción.
- Migración `0003_client_consumer_final` aplicada; imágenes compiladas y servicios actualizados. Verificación HTTP posterior: web 200, login 200, API sin sesión 403.
- La extracción opcional de texto con MiKTeX no se completó porque su instalación local requiere configuración. La generación del PDF sí se ejecutó y su plantilla se cubre con tests.

## Diseño y archivo de PDF — 7 de noviembre de 2026

- Referencia inspeccionada localmente: `YEHUIN OCTUBRE 1382.pdf`, tres copias A4. No se subió ese archivo de referencia a Drive.
- Logo tomado de `Manejo de horas/public/assets/kairos-logo.svg`; versión vectorial monocroma preparada en `backend/billing/assets/kairos-logo-bw.svg`.
- Nuevo documento: tres copias, datos fiscales congelados, importes con formato argentino, QR y marca de homologación. Se regeneró la factura interna 1, conservando número y CAE, sin llamar a ARCA.
- Nombre: `CLIENTE DE PRUEBA KAIROS NOVIEMBRE B-00001-00000001.pdf`; 44.301 bytes. Se renderizó e inspeccionó visualmente la distribución.
- Carga realizada mediante el conector Drive en la carpeta PRUEBA INTEGRACION. ID del archivo: `1j4VquewGN_Lc8Rp7Wr3OERZ3wLn4iPP7`. Lectura de metadatos y listado de la carpeta confirmaron nombre, tamaño y destino.
- [Abrir PDF guardado](https://drive.google.com/file/d/1j4VquewGN_Lc8Rp7Wr3OERZ3wLn4iPP7/view?usp=drivesdk).
- Registro local de archivo marcado como uploaded con el ID verificado; la aplicación muestra el enlace y no vuelve a subir esa muestra.
- Tests: nombres basados en período y cliente congelado, tres copias con texto y totales correctos, generación determinista, archivo único ante doble tarea, recuperación después de timeout, bloqueo de archivos en otra carpeta y falta de OAuth sin alterar el estado fiscal.
- Migración 0004 aplicada y servicios actualizados. Web y login 200, API sin sesión 403. Posteriormente el usuario completó la autorización propia del backend según `DRIVE.md`.

## Autorización y carga real de Drive desde Docker

- Detectados los archivos de cliente OAuth y autorización, sin mostrar su contenido.
- Lectura de la carpeta: HTTP 200, PRUEBA INTEGRACION, `canAddChildren=true`.
- `python manage.py check_drive --upload-test`: correcto. Se reservó un ID, cargó un PDF técnico mediante el cliente REST del backend y recuperó sus metadatos.
- Tamaño y checksum MD5 del archivo de diagnóstico coinciden con los bytes locales. Sólo después de comprobar ID, carpeta, clave de aplicación y contenido se envió ese archivo a la papelera; un GET posterior confirmó `trashed=true`.
- El listado de la carpeta, mediante el conector, conservó únicamente LEEME y la factura original de la muestra.
- No se emitieron comprobantes ni se llamó a ARCA durante esta comprobación. La prueba utilizó las credenciales del contenedor, no el conector de ChatGPT.
- Servicios recreados con la configuración actual; el archivo de futuros comprobantes autorizados queda habilitado en los ciclos de Beat.

## Envío SMTP real — 7 de noviembre de 2026

- Archivo de contraseña de aplicación detectado; no se mostró su contenido.
- Migración 0005 aplicada y modelo InvoiceEmail verificado sin cambios pendientes de migraciones.
- Gmail SMTP con STARTTLS y certificado verificado aceptó una copia del PDF de la factura interna 1 desde `kairos.tdf.admi@gmail.com` para `eliaslipovetzky23@gmail.com`.
- Message-ID: `<179403821562.1.16649453344858045850@kairos.local>`. Estado guardado: sent. No confirma lectura ni recepción en bandeja de entrada.
- No se llamó a ARCA ni se generó otro comprobante durante el envío.
- Envío automático habilitado manteniendo EMAIL_TEST_RECIPIENT para que todos los correos nuevos vayan exclusivamente a la cuenta personal de pruebas.
- Tests SMTP incluyen no duplicación, destinatario forzado, PDF/CAE, backoff, errores de autenticación, rechazo explícito, resultado incierto y QUIT fallido tras la aceptación.

## RabbitMQ

Al iniciar Celery se detectó que RabbitMQ 4.3 rechaza las colas transitorias no exclusivas. Se configuraron las colas de control y eventos como exclusivas y se requiere Celery >=5.6.3 con Kombu >=5.7. Las colas de tareas mantienen la configuración durable predeterminada. Referencia: [configuración oficial de Celery](https://docs.celeryq.dev/en/stable/userguide/configuration.html#control-queue-exclusive).

Los tests con mocks comprueban el comportamiento ante respuestas simuladas. No sustituyen la prueba de integración con el servicio externo. La entrega es un piloto para validar, no una integración homologada ni un despliegue de producción.

## Automatización y controles — 7/11/2026

- Suite: 62 tests; 61 correctos y 1 online omitido por diseño. Un test adicional específico verifica que datos incompletos impiden SMTP y generan aviso: correcto.
- Migración 0006 aplicada; roles Consulta, Operación y Administración configurados.
- Datos faltantes bloquean antes de ARCA y SMTP. Importes variables faltantes dejan aviso sin generar facturas. Lotes atómicos e idempotentes; fechas vencidas requieren revisión y correcciones conservan historial.
- Backup PostgreSQL restaurado correctamente en base temporal UUID: 24 migraciones y la factura existente recuperadas. Base principal intacta. Servicio diario iniciado.
- Plantilla de producción validada sintácticamente sin ejecutarla. Informe ready=false: faltan TLS, credenciales fiscales de producción y revisión de activación.
- Lote 1 automático: A 00001-00000001, CAE 86451063897055; B 00001-00000002, CAE 86451063897042. Neto 100, IVA 21, total 121 cada una. Consulta independiente ARCA homologación: resultado A, vencimiento 20261117 para ambas.
- Segundo ciclo automático de Beat: ambas facturas archivadas en Drive y correo aceptado por SMTP exclusivamente para eliaslipovetzky23@gmail.com. No confirma entrega en bandeja ni lectura.
- PDF A: https://drive.google.com/file/d/14alQGAJ2av8RNn22pPQzZinv72wjkuJv/view
- PDF B: https://drive.google.com/file/d/1qkcwiTypK2zQttIcqDxDtxzVINGxwV3F/view
- API autenticado: invoices, batches, recurring-plans, alerts y audit responden 200 con host permitido y usuario administrativo.

## Interfaz modular, CSV, calendario, mensajes y acceso — 7/11/2026

- Backend: 82 tests; 81 correctos y 1 online omitido por diseño. Se verifican importación atómica, previa sin escrituras, borrador sin emisión, aprobación explícita, clientes inexistentes, duplicados, mensaje CSV, conservación de snapshots y CSRF de acceso anónimo.
- Login/registro: contraseñas validadas, alta inactiva sin privilegios aunque se soliciten flags administrativos, cierre de sesión y límites de intentos persistidos en PostgreSQL.
- Frontend: 4 tests de lógica correctos para paginación completa, zona horaria de Argentina, meses bisiestos y clasificación de eventos.
- Chromium: 14 escenarios correctos, 7 en escritorio y 7 en móvil, con APIs simuladas: navegación, filtros, edición e historial, calendario a formulario, revisión/aprobación CSV, personalización de mensajes, login/logout y registro pendiente. Capturas revisadas visualmente. Sin desbordamiento horizontal de la página en las vistas verificadas.
- Smoke real: login de la cuenta administrativa existente y lectura de las ocho pantallas contra el backend local, sin errores de API ni JavaScript; cierre de sesión comprobado. Sin crear clientes, facturas, cuentas ni envíos reales durante ese smoke.
- Migración 0007 aplicada; comprobación de migraciones sin cambios pendientes. Docker compila con lock de npm y npm ci. Respaldo manual posterior a la migración generado correctamente.
- La ampliación se prueba sin llamar a ARCA ni SMTP. Se conservan los tres comprobantes previos y el bloqueo de correo a clientes reales. Las pruebas anteriores de homologación se describen más arriba y no se repitieron para esta interfaz.

## Corrección del login por 127.0.0.1 — 7/11/2026

Nginx conservaba el nombre del host pero descartaba el puerto al reenviar a Django. Esto rechazaba el origen http://127.0.0.1:8081 en la comprobación CSRF. Se conserva ahora Host con su puerto mediante $http_host, tanto en el proxy local como en la plantilla de producción. CSRF permanece habilitado y sus rechazos devuelven JSON con una explicación legible.

Ocho tests de autenticación correctos, incluidos origen local con puerto y rechazo de un origen externo. Login y logout reales de la cuenta de prueba comprobados mediante Chromium en localhost:8081 y 127.0.0.1:8081, sin emitir facturas ni enviar correos.

## Limpieza: campos de servicio, ejemplos y exportes CSV — 8/11/2026

- Migración 0008 aplicada: lugar de servicio, referencia de contrato/orden y condición de venta para facturas y reglas mensuales; campos vacíos por defecto para los registros anteriores.
- Se exponen horas y tarifa en formulario y CSV. El neto se calcula con aritmética entera en la interfaz y se valida con Decimal en el backend. Abonos y trabajos cerrados conservan cantidad 1 y unidad servicio.
- Backend: 91 tests, 90 correctos y 1 online omitido. Incluyen PDF con lugar/referencia/condición, validación de horas, columnas opcionales vacías, ejemplos descargados que efectivamente se importan como borrador y exportes filtrados con protección frente a fórmulas de planilla.
- Frontend: 5 tests de lógica correctos; Chromium: 18 escenarios correctos en escritorio y móvil, incluida carga por horas, cambio a servicio cerrado y consulta del formato antes de seleccionar un archivo.
- Smoke local real: lectura de ocho pantallas, formato de clientes y formato de facturas obtenido del backend, sin errores. Sin importar los ejemplos ni emitir o enviar comprobantes.
- Se mantiene compatibilidad con CSV de las diez columnas originales. Los ejemplos y metadatos se generan desde un esquema común y los nuevos CSV agregan horas, tarifa, lugar, referencia y condición de venta.
