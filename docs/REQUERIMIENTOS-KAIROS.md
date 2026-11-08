# Kairos — Sistema de facturación de servicios

Actualizado: 7 de noviembre de 2026. Versión: 0.3. Documento para revisión de la empresa.

## Objetivo

Centralizar los clientes y automatizar la emisión de sus facturas de servicios ante ARCA. El sistema debe permitir conocer qué se programó, qué fue autorizado y qué requiere intervención, evitando facturar dos veces el mismo servicio y período.

Kairos será la única entidad emisora. El CUIT, punto de venta y datos fiscales del emisor están pendientes de configuración. Los usuarios serán integrantes autorizados de Administración. La facturación se realizará mediante WSFEv1 y autenticación WSAA.

## Funcionamiento esperado

1. Administración registra clientes o importa una planilla CSV con formato definido.
2. Selecciona un cliente, concepto, período e importe y programa fecha/hora de emisión.
3. El sistema valida datos y guarda una copia de los datos utilizados para facturar.
4. Al llegar la fecha, procesa la emisión automáticamente ante ARCA.
5. Si ARCA autoriza, conserva número, CAE, vencimiento y observaciones, y permite descargar el PDF.
6. Si falla una conexión, consulta el estado del comprobante antes de reenviar. Los rechazos o discrepancias quedan visibles para revisión.

## Alcance del MVP entregado

| ID | Requerimiento | Criterio de aceptación |
|---|---|---|
| RF-01 | Acceso con usuario y contraseña | Una petición sin sesión no puede consultar ni crear información operativa. |
| RF-02 | Alta, consulta y actualización de clientes | Se conservan nombre, documento, domicilio, email, condición IVA y estado. No se repite tipo y número de documento. |
| RF-03 | Importación CSV de clientes | Valida todas las filas; si una falla no se importa ninguna. Informa la fila problemática. Hasta 5000 filas y 2 MB. |
| RF-04 | Crear y programar facturas | Permite un cliente por solicitud, concepto, período, neto, fechas de servicio, vencimiento y fecha/hora. API e interfaz web. |
| RF-05 | Emisión automática | Beat detecta las pendientes cada minuto y un worker las procesa cuando hay conectividad y credenciales. No promete ejecución al segundo exacto. |
| RF-06 | Facturas de servicios A/B | En esta versión: ARS, un concepto, exento de IVA por defecto. Administración puede seleccionar agregar IVA 21% sobre el importe ingresado. La elección se guarda por factura; la condición fiscal del cliente es independiente. Sin otros tributos. |
| RF-07 | Evitar duplicados | Restricciones por cliente/concepto/período, origen externo y número fiscal; consulta de ARCA y bloqueo de serie ante resultado incierto o discrepancia. |
| RF-08 | Trazabilidad | Conserva creador, fechas, estado, cantidad de intentos, solicitud fiscal, CAE y observaciones de autorización. No permite modificar facturas por API. |
| RF-09 | Recuperación manual | Permite solicitar reintento de pendientes o inciertas. No permite forzar un nuevo número para eludir una operación no resuelta. |
| RF-10 | PDF | Descarga autenticada, formato inspirado en la factura de referencia, logo Kairos en negro y tres copias. Datos congelados, CAE, QR y marca de homologación. Nombre: cliente + mes del servicio + código completo del comprobante. |
| RF-11 | Importe variable | El importe puede ingresarse manualmente para cada factura. La API también admite horas y tarifa, validando su coincidencia con el neto. |
| RF-12 | Pruebas ARCA | Tests offline del contrato y recuperación; comando y prueba real de homologación habilitada expresamente con credenciales propias. |
| RF-13 | Archivo en Google Drive | Destino: carpeta PRUEBA INTEGRACION indicada por el usuario. Estado y reintentos separados de la emisión. Un ID reservado evita duplicados tras cortes de conexión. La automatización requiere autorización OAuth propia del backend. |
| RF-14 | Correo con factura adjunta | Se envía el PDF después de la autorización, con estado independiente de ARCA y Drive. Destinatario congelado y Message-ID persistente. Reintentos acotados sólo ante fallos conocidos. En homologación, todos los envíos se redirigen a la casilla de pruebas configurada. |

La programación del MVP es una ejecución por factura, no una regla mensual recurrente. Se pueden crear varias facturas con distintas fechas. La pantalla muestra hasta 100 registros; la API ofrece paginación.

El piloto admite CUIT, DNI y consumidor final sin identificar. Esta última modalidad usa documento tipo 99/número 0 y condición IVA 5; se comprobó su aceptación en homologación para una factura B exenta de ARS 100.00. Otros importes y escenarios requieren validar las reglas de identificación aplicables.

## Alcance posterior al MVP

- Lotes con selección de varios clientes y reglas recurrentes mensuales, con pausa y vista previa.
- Importación de importes variables mediante CSV.
- Flujo de reenvío intencional y resolución manual de entregas inciertas de correo. La primera entrega automática con PDF ya está implementada.
- Integración con Recursos Humanos para obtener horas aprobadas, tarifa y ajustes mediante API. Se conservarán origen e identificador externo sin compartir tablas internas.
- Flujo administrativo para corregir y resolver rechazos/bloqueos sin perder el historial.
- Perfiles de acceso diferenciados, auditoría por evento, alertas y operación de backups.
- Otras alícuotas, varios ítems, percepciones, operaciones no gravadas y otras monedas, si se requieren.

## Fuera de alcance

Liquidación de sueldos, registro de asistencia, contabilidad general, gestión de cobros/deuda, conciliación bancaria, varias entidades emisoras y notas de crédito/débito. Su incorporación requiere una ampliación del alcance.

## Requisitos técnicos y operativos

- PostgreSQL; Django REST Framework; Vue; Docker Compose; Nginx como proxy reverso.
- RabbitMQ como broker, Celery workers para ejecutar tareas y una única instancia de Celery Beat para despacharlas.
- PostgreSQL es la fuente persistente de las programaciones. La reentrega de mensajes no debe duplicar emisiones. Las series se serializan con bloqueos de fila PostgreSQL.
- Secretos en variables de entorno o archivos montados, nunca en el repositorio. Datos operativos en la DB. Importes decimales y redondeo a dos decimales.
- Zona horaria de negocio: Argentina. La API usa fechas ISO y horas con zona.
- Volúmenes persistentes para DB, RabbitMQ y datos de ejecución. El operador debe respaldar PostgreSQL y probar la restauración antes de producción.
- Despliegue inicial accesible sólo en localhost:8080. Publicación externa con dominio, TLS, cookies seguras y revisión operativa será una etapa posterior.
- Exclusivamente homologación en esta entrega. El pase a producción requiere credenciales, validación fiscal de Kairos y una revisión específica.

## Decisiones de negocio pendientes

Datos fiscales de producción del emisor; punto de venta de producción; códigos de condición IVA de clientes; responsables de operación; política para fechas vencidas; política de renovación de OAuth para uso permanente de Drive; remitente de correo; reglas de recurrencia y origen/aprobación de horas de RR. HH.

Carpeta acordada: https://drive.google.com/drive/folders/1lLQtlG4nNceO-Qq3Ym983lQMg-VUiv9e. El piloto guarda los archivos directamente allí, sin crear subcarpetas.

## Regla de IVA acordada

Los servicios se crean como exentos por defecto. Se puede agregar IVA 21% por factura. Por ejemplo, un servicio de $100.000 exento totaliza $100.000; con IVA 21% totaliza $121.000. El listado muestra tratamiento y total, y el PDF distingue importe exento de neto gravado. La migración no cambia a exentas las facturas anteriores creadas con 21%.

## Evidencia y límites de aceptación

Ver `VALIDACION.md`. Los tests con respuestas simuladas no acreditan homologación real. La aceptación de la integración requiere ejecutar la prueba autenticada y emitir/consultar un comprobante de prueba con los datos de Kairos. La falta de credenciales se documenta en `HOMOLOGACION.md`.

## Ampliación del alcance del piloto — 7/11/2026

El sistema permite preparar, revisar y aprobar lotes de facturas y configurar reglas mensuales fijas o variables. Los importes variables se aprueban por período; si faltan, no se genera la factura y se avisa en el panel. Ningún dato obligatorio faltante se completa por suposición: bloquea la emisión o el envío y requiere corrección.

La administración dispone de conciliación con ARCA, corrección y reprogramación de intentos sin autorización, cancelación de intentos y resolución explícita de correos inciertos. Las acciones se registran con usuario y motivo. Los comprobantes autorizados conservan sus datos; no se implementan notas de crédito en este alcance.

Hay permisos diferenciados de consulta, operación y administración, respaldo diario PostgreSQL y verificación de restauración aislada. Se preparan plantillas de despliegue HTTPS y un informe de requisitos pendientes, sin activar producción. Los correos reales a clientes permanecen excluidos y todos los envíos del piloto se dirigen a la casilla de pruebas. Los avisos están en la aplicación, sin notificaciones de alerta por email todavía.

Guía: [Operación del piloto](OPERACION.md).

## Interfaz y experiencia de uso — ampliación del 7/11/2026

La aplicación se organiza en Resumen, Clientes, Facturas, Calendario, Lotes e importaciones, Reglas mensuales, Plantillas de correo y Avisos e historial, con navegación y presentación adaptable en tonos azules.

El usuario confirmó que la misma persona puede cargar, revisar y aprobar CSV y facturación. La importación de facturas nunca emite directamente: valida, permite revisar, guarda un borrador y requiere aprobación explícita. Se incorpora edición de clientes, historial por cliente, búsqueda y filtros de comprobantes y totales mensuales por fecha de emisión.

El calendario distingue facturas, borradores y próximas reglas activas, en hora de Argentina. Seleccionar un día permite programar una emisión. Los totales separan autorizadas y pendientes; el alcance sigue excluyendo cobros y saldos.

Se incorporan mensajes de correo personalizados y plantillas reutilizables. Cada factura guarda una copia de su mensaje para evitar cambios retroactivos al editar una plantilla. El texto puede usar variables acotadas de cliente y facturación, con vista previa y conservación obligatoria de la advertencia de homologación.

Login y registro están integrados en la app. Por tratarse de un servicio interno con datos fiscales, registrarse genera una cuenta pendiente, sin permisos ni acceso automático. Un administrador debe activarla y asignar su rol. El registro no habilita envíos reales ni producción fiscal.

Los detalles de formato CSV, acceso y operación están en [Interfaz y flujos](INTERFAZ-Y-FLUJOS.md).

## Servicios de limpieza y CSV — 8/11/2026

Se confirman dos modalidades: abono o trabajo cerrado con cantidad 1 y unidad servicio; y facturación por horas con tarifa neta. No se agregan unidades de jornadas ni metros cuadrados. Horas y tarifa se cargan juntas y su producto, redondeado a dos decimales, debe coincidir con el neto.

Se agregan lugar del servicio, referencia de contrato/orden y condición de venta. Son datos opcionales o recomendados para mantener compatibilidad, se conservan en cada factura y se muestran en el PDF. Se pueden definir también en las reglas mensuales.

Las pantallas de CSV permiten consultar el formato, obligatoriedad, explicación y ejemplos antes de cargar archivos. Las plantillas descargables y el importador comparten esquema. Se mantienen las diez columnas anteriores y se admiten cinco columnas opcionales adicionales. Clientes y facturas permiten exportar los resultados filtrados.

Detalle de campos y alcance: [Facturación de limpieza](FACTURACION-LIMPIEZA.md).
