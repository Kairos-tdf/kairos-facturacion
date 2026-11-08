# Interfaz y flujos de trabajo

## Decisiones acordadas

- El alcance sigue siendo facturación. No se registran cobros, deudas ni saldos de clientes.
- La misma persona con permiso de Operación puede cargar el CSV, revisar el borrador y aprobar la facturación. Cada decisión queda asociada a su usuario.
- Datos faltantes bloquean emisión y envío. Los avisos se muestran en la aplicación.
- Se mantienen ARCA homologación y el destinatario forzado de pruebas. No se habilita producción ni correo a clientes reales.

## Pantallas

| Pantalla | Función |
|---|---|
| Resumen | Totales autorizados y pendientes por mes de emisión, clientes activos e intentos que requieren atención. Los totales incluyen IVA y no representan cobranzas. Los borradores no se suman. |
| Clientes | Alta, edición, búsqueda por nombre/documento/correo, filtro activo/inactivo e historial de comprobantes. Editar el cliente no cambia los datos congelados en facturas existentes. |
| Facturas | Programación individual, filtros por cliente, estado y mes; búsqueda por cliente, concepto, número o CAE; detalle, PDF, Drive y acciones administrativas con confirmación. |
| Calendario | Vista mensual y agenda diaria de facturas, lotes borrador y próxima ejecución de reglas activas. Seleccionar una fecha permite abrir el formulario de programación. |
| Lotes e importaciones | Carga manual por selección de clientes o importación CSV; validación, vista previa, borrador y aprobación separada. |
| Reglas mensuales | Alta, edición, pausa y reprogramación; importes fijos o variables aprobados por período. |
| Plantillas de correo | Crear, editar y desactivar plantillas; asunto y mensaje con variables; vista previa sin envío. |
| Avisos e historial | Pendientes de resolución y registro de decisiones, importaciones, accesos y modificaciones. |

El calendario usa hora de Argentina, incluso si el navegador está configurado en otra zona horaria. Los lotes aprobados se representan por sus facturas, evitando duplicar eventos. Las reglas muestran sólo la próxima ejecución conocida: no se dibujan facturas futuras que todavía no existen. Las reglas pausadas y las facturas canceladas no aparecen.

## CSV de clientes

Descargar la plantilla desde Clientes. Columnas, en este orden:

```csv
name,document_type,document_number,vat_condition,address,email,active
```

Formato UTF-8, con coma o punto y coma; máximo 2 MB y 5.000 filas. Conservar los documentos como texto en la planilla para evitar notación científica. Los códigos de documento son 80 (CUIT), 96 (DNI) o 99 (consumidor final sin identificar, número 0 y condición IVA 5).

Primero se valida y se muestra una previa. Confirmar crea clientes nuevos; no reemplaza documentos existentes. Si una fila falla, no se importa ninguna. Los cambios de clientes existentes se realizan con Editar.

## CSV de facturas

Descargar la plantilla desde Lotes e importaciones. Columnas, en este orden:

```csv
document_type,document_number,concept,period,invoice_type,net_amount,vat_treatment,service_from,service_to,due_date
```

Máximo 2 MB y 500 filas. El cliente debe existir y estar activo. Usar períodos `YYYY-MM`, fechas `YYYY-MM-DD`, tipo 1 para A o 6 para B, neto con punto decimal y tratamiento `exempt` o `vat_21`. Las fechas del ejemplo deben ajustarse al período real.

Se pueden agregar al final las columnas opcionales `hours,hourly_rate,service_location,contract_reference,payment_terms`. Las diez columnas originales siguen siendo válidas. Si se completan horas, la tarifa también es obligatoria y el neto debe coincidir con el cálculo redondeado a dos decimales. Vaciar ambas columnas representa un servicio cerrado de cantidad 1.

El botón **Ver formato y ejemplo** muestra las columnas, requisitos, formatos y filas ficticias antes de seleccionar un archivo. La plantilla descargable se genera con el mismo esquema del importador y fechas de ejemplo actualizadas. Hay ejemplos de abono y de limpieza por horas. Ver [Campos de facturación de limpieza](FACTURACION-LIMPIEZA.md).

Clientes y Facturas permiten exportar los resultados filtrados a CSV. El CSV de facturas contiene datos del servicio, no es una constancia de autorización ni sustituye el PDF fiscal. Exportar no emite ni modifica registros; reimportar conserva las validaciones contra duplicados y necesita aprobación.

Ingresar nombre y fecha/hora de programación del lote. Esa fecha se aplica a todas las filas y determina la fecha de emisión. El mensaje de correo seleccionado también se copia a todas las filas; las variables se resuelven para cada cliente y comprobante.

El flujo es **validar → revisar previa → guardar borrador → revisar lote → aprobar y programar**. Validar o guardar un borrador no crea facturas emitibles. Aprobar vuelve a validar los datos actuales y crea todas las facturas en una transacción. No se aprueba parcialmente un archivo.

## Mensajes y plantillas

En una factura, lote o regla, abrir Personalizar mensaje de correo. Elegir una plantilla copia su contenido al formulario; se puede ajustar para ese caso sin cambiar la plantilla original. Un mensaje vacío utiliza el estándar.

Variables disponibles: `{{cliente}}`, `{{periodo}}`, `{{total}}`, `{{numero}}`, `{{vencimiento}}`, `{{concepto}}`.

Los mensajes son texto plano, con límites de 180 caracteres de asunto y 10.000 de cuerpo. No ejecutan código ni HTML. El backend rechaza variables desconocidas y saltos de línea en el asunto. La advertencia de homologación se agrega siempre y el PDF se adjunta automáticamente.

La factura guarda una copia del asunto y cuerpo elegidos. Editar una plantilla no cambia lotes o facturas ya preparados. En una regla mensual, editar su mensaje afecta las facturas que se generen después; las anteriores conservan su contenido. El número definitivo se completa al autorizar, no en la vista previa.

## Login y registro

El acceso está integrado en la interfaz: `/#/ingresar` y `/#/registro`. Se utilizan sesiones Django y protección CSRF; las contraseñas no se guardan en el navegador. El cierre de sesión limpia los datos cargados en la interfaz.

El registro crea una cuenta **inactiva, sin permisos y sin sesión iniciada**. Un administrador debe abrir Django Admin → Usuarios, verificar la solicitud, activar la cuenta y asignar Consulta, Operación o Administración. No otorgar acceso de administrador de Django a quien sólo necesite operar facturación.

El registro exige contraseña de al menos 12 caracteres y aplica los validadores de Django. Los límites de intentos se guardan en PostgreSQL: 20 solicitudes de login y 6 de registro por IP cada 15 minutos. Nginx sobrescribe X-Real-IP y el backend permanece en la red privada de Compose. No exponer el puerto del backend directamente. El restablecimiento de contraseña lo realiza por ahora un administrador; no hay recuperación automática por correo ni verificación de email.

## Organización del código

`frontend/src/screens` contiene las pantallas. `components` agrupa formularios, calendario, tablas, importador, diálogos y elementos visuales reutilizables. `composables` maneja sesión, navegación y datos compartidos. `lib` concentra API, fechas de Argentina, eventos y vista previa de mensajes.

Las lecturas recorren todas las páginas de la API para no calcular totales ni calendarios sólo sobre los primeros 100 registros. La tabla de comprobantes pagina los resultados en bloques de 25. En este piloto pequeño los filtros se ejecutan en el navegador; si crece el volumen, deberán trasladarse al servidor.

```powershell
npm --prefix frontend ci
npm --prefix frontend test
npm --prefix frontend run build
node frontend/node_modules/@playwright/test/cli.js install chromium
npm --prefix frontend run test:e2e
```

Los tests de navegador usan respuestas simuladas y no emiten ni envían. `npm --prefix frontend run test:local` verifica login y lectura de las ocho pantallas contra el piloto local, con la cuenta administrativa existente y su archivo de contraseña, sin escribir ese secreto en logs ni guardar sesiones en disco.
