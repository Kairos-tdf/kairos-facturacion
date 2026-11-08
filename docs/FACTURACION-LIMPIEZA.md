# Campos de una factura de limpieza

Revisión del piloto: 8 de noviembre de 2026.

## Modalidades acordadas

- **Abono o servicio cerrado:** importe acordado, cantidad 1 y unidad servicio. No se agregan jornadas ni metros cuadrados como unidades. La descripción puede explicar el trabajo sin desglosar su cálculo comercial.
- **Por horas:** horas realizadas y tarifa neta por hora. La aplicación calcula el neto y el backend exige que coincida con horas × tarifa, con redondeo a dos decimales.

## Datos que pide el sistema

| Dato | Cómo se completa |
|---|---|
| Emisor | CUIT, razón social, domicilio, condición IVA, Ingresos Brutos e inicio de actividades. Se configuran y se guardan en la factura; no se repiten en cada CSV. |
| Cliente | Seleccionar uno activo, con identificación, condición IVA, domicilio y correo completos. En el CSV se referencia por tipo y número de documento. |
| Comprobante | Factura A o B; el punto de venta proviene de la configuración. |
| Descripción | Identificar el servicio, por ejemplo Limpieza de oficinas o Abono mensual de limpieza. |
| Período | Mes de referencia, inicio y fin del servicio. |
| Fecha de emisión | Se determina con la fecha y hora programadas, en hora de Argentina. |
| Vencimiento de pago | Fecha explícita. Este piloto exige que no sea anterior al final del servicio. |
| Neto e IVA | Importe positivo en pesos, sin IVA. Exento por defecto o 21% adicional. No se infiere una exención por tratarse de limpieza. |
| Horas y tarifa | Sólo para facturación por horas. Se completan juntas y deben ser positivas. No se usan para un servicio cerrado de cantidad 1. |

El número de comprobante, CAE, vencimiento del CAE y QR se obtienen o generan al autorizar. No deben inventarse ni incluirse en un CSV de carga.

## Campos agregados

| Campo | CSV | Uso |
|---|---|---|
| Horas realizadas | `hours` | Ya existía en el modelo; ahora se puede cargar desde la interfaz y CSV. |
| Tarifa neta por hora | `hourly_rate` | Ya existía en el modelo; ahora se puede cargar desde la interfaz y CSV. |
| Lugar del servicio | `service_location` | Opcional: sede o dirección donde se presta la limpieza, distinta del domicilio fiscal. Se muestra en el detalle del PDF. |
| Referencia de contrato / orden | `contract_reference` | Opcional: hasta 100 caracteres. Se muestra en el PDF. |
| Condición de venta | `payment_terms` | Recomendado completar, por ejemplo Contado o Cuenta corriente. Se muestra en el PDF; no registra cobros. Se mantiene opcional por compatibilidad y no se inventa un valor. |

Lugar, referencia y condición de venta también pueden guardarse en una regla mensual y se copian a sus nuevas facturas. Las reglas variables siguen aprobando un neto por período; el detalle de horas se carga en una factura individual o un CSV. No hay todavía integración con RR. HH.

## CSV con ejemplo visible

En Clientes o Lotes e importaciones, abrir **Ver formato y ejemplo** para consultar cada columna y ver filas completas. Se puede desplegar el texto CSV y descargar exactamente ese ejemplo.

Se aceptan archivos UTF-8, con coma o punto y coma. Decimales con punto, fechas `YYYY-MM-DD` y período `YYYY-MM`. Las diez columnas originales de facturas siguen funcionando; las cinco nuevas son opcionales al final. Los importes de las muestras son ficticios.

Ejemplos de cálculo:

| Caso | Cantidad | Unidad | Neto | IVA |
|---|---|---|---|---|
| Abono mensual | 1 | servicio | 150000.00 | Según tratamiento aprobado |
| Limpieza por horas | 16 | horas | 16 × 1500.00 = 24000.00 | Según tratamiento aprobado |

La importación valida todo el archivo, guarda un borrador y requiere revisión y aprobación antes de programar. Si falta una de las dos columnas de horas o el cálculo no coincide, no se guarda el lote.

## Alcance fiscal de esta revisión

El WSFEv1 utilizado autoriza importes sin detalle de ítems. La descripción, cantidad, precio y datos del servicio se conservan en la aplicación y el PDF. El sistema continúa en homologación y no se habilita producción con estos cambios.

El contador debe confirmar los datos fiscales, IVA, comprobante aplicable, fechas y presentación del PDF para las operaciones reales de Kairos. Esta revisión de campos no sustituye su conformidad.

Referencias oficiales: [ARCA, datos de los comprobantes](https://www.arca.gob.ar/fe/emision-autorizacion/datos-comprobantes.asp), [documentación de WSFEv1](https://www.arca.gob.ar/ws/documentacion/ws-factura-electronica.asp), [manual de facturación electrónica](https://www.arca.gob.ar/fe/ayuda/documentos/wsfev1-RG-4291.pdf).
